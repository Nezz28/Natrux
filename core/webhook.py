"""Messages Discord (webhook) : texte simple, ou cartes (« embeds ») avec images jointes."""
import json
import threading
import urllib.request
import uuid

HONEY = 0xF5B301
GREEN = 0x30D158
RED = 0xFF5A52
GRAY = 0x8D8D9A


def _valid(url):
    return bool(url) and url.startswith("https://")


def _post(url, payload, files=None):
    """files : liste de (nom, octets PNG). Envoi en multipart si des fichiers sont joints."""
    headers = {"User-Agent": "Natrux/1.0"}
    if files:
        boundary = uuid.uuid4().hex
        parts = [(f'--{boundary}\r\nContent-Disposition: form-data; name="payload_json"\r\n'
                  "Content-Type: application/json\r\n\r\n").encode() + json.dumps(payload).encode() + b"\r\n"]
        for i, (name, data) in enumerate(files):
            parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="files[{i}]"; '
                          f'filename="{name}"\r\nContent-Type: image/png\r\n\r\n').encode() + data + b"\r\n")
        body = b"".join(parts) + f"--{boundary}--\r\n".encode()
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    else:
        body = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers)
    urllib.request.urlopen(req, timeout=20).close()


def send(url, message):
    """Message texte simple (en arrière-plan)."""
    if not _valid(url):
        return

    def run():
        try:
            _post(url, {"content": message[:1900], "username": "Natrux"})
        except Exception:  # noqa: BLE001
            pass
    threading.Thread(target=run, daemon=True).start()


def ping(url, user_id, message):
    """Message qui mentionne (ping) la personne sur Discord, si son identifiant est donné."""
    if not _valid(url):
        return
    uid = "".join(ch for ch in str(user_id or "") if ch.isdigit())
    payload = {"username": "Natrux", "content": (f"<@{uid}> " if uid else "") + message[:1800],
               "allowed_mentions": {"users": [uid] if uid else []}}

    def run():
        try:
            _post(url, payload)
        except Exception:  # noqa: BLE001
            pass
    threading.Thread(target=run, daemon=True).start()


def send_embed(url, title, description="", fields=None, color=HONEY, images=None, wait=False):
    """Carte Discord. fields : [(nom, valeur, en_ligne)], images : [(nom.png, octets)].
    La 1re image s'affiche dans la carte, les autres en pièces jointes."""
    if not _valid(url):
        return False
    embed = {"title": title[:250], "color": color,
             "footer": {"text": "Natrux · Bee Swarm macro for Linux"}}
    if description:
        embed["description"] = description[:4000]
    if fields:
        embed["fields"] = [{"name": str(n)[:250], "value": str(v)[:1000] or "—", "inline": bool(i)}
                           for n, v, i in fields[:25]]
    if images:
        embed["image"] = {"url": f"attachment://{images[0][0]}"}
    payload = {"username": "Natrux", "embeds": [embed]}
    result = {"ok": False}

    def run():
        try:
            _post(url, payload, images)
            result["ok"] = True
        except Exception:  # noqa: BLE001
            pass
    t = threading.Thread(target=run, daemon=True)
    t.start()
    if wait:
        t.join(25)
    return result["ok"] if wait else True


def status(url, text, color=GRAY, image=None):
    """Petit message d'état à la Natro : « [23:30:17] Converting: Balloon », avec une image
    éventuelle (capture du jeu, ou le compteur de miel / pollen)."""
    if not _valid(url):
        return
    import time
    embed = {"description": f"[{time.strftime('%H:%M:%S')}] {text}"[:4000], "color": color}
    files = None
    if image:
        embed["image"] = {"url": "attachment://screen.png"}
        files = [("screen.png", image)]
    payload = {"username": "Natrux", "embeds": [embed]}

    def run():
        try:
            _post(url, payload, files)
        except Exception:  # noqa: BLE001
            pass
    threading.Thread(target=run, daemon=True).start()
