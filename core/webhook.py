"""Envoi (facultatif) de messages de statut vers un webhook Discord."""
import json
import threading
import urllib.request


def send(url, message):
    if not url or not url.startswith("https://"):
        return

    def _post():
        try:
            data = json.dumps({"content": message[:1900], "username": "Natrux"}).encode()
            req = urllib.request.Request(url, data=data, headers={
                "Content-Type": "application/json", "User-Agent": "Natrux/1.0"})
            urllib.request.urlopen(req, timeout=10).close()
        except Exception:
            pass

    threading.Thread(target=_post, daemon=True).start()
