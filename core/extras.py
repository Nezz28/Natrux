"""Collectes de Natro en plus des distributeurs : événement Beesmas, Honeystorm, Honey Wreath.
Recopié de natro_macro.ahk (nm_Stockings, nm_Feast, nm_GingerbreadHouse, nm_SnowMachine,
nm_Candles, nm_Samovar, nm_LidArt, nm_GummyBeacon, nm_RBPDelevel, nm_Honeystorm, nm_Wreath) :
mêmes recharges, même trajet (natro/paths/gtc-*.ahk), même ramassage après le E."""
import threading
import time
import urllib.request

from .inputs import BTN_LEFT

# (id, nom, recharge en s, il faut le canon)
BEESMAS = [
    ("stockings", "Stockings", 3600, False),
    ("feast", "Beesmas Feast", 5400, False),
    ("gingerbread", "Gingerbread House", 7200, False),
    ("snowmachine", "Snow Machine", 7200, False),
    ("candles", "Candles", 14400, False),
    ("samovar", "Samovar", 21600, False),
    ("lidart", "Lid Art", 28800, False),
    ("gummybeacon", "Gummy Beacon", 28800, True),
    ("rbpdelevel", "Robo Bear Party De-Level", 10800, True),
    ("wreath", "Honey Wreath", 1800, False),     # sur le chemin du retour à la ruche, à pied
]
OTHER = [
    ("honeystorm", "Honeystorm", 14400, False),
]
WAIT_AFTER_E = {"stockings": 0.5, "feast": 3, "gingerbread": 3, "snowmachine": 0, "candles": 4,
                "samovar": 5, "lidart": 5, "gummybeacon": 0.5, "rbpdelevel": 0.5, "honeystorm": 0}

# ------------------------------------------------------------------ l'événement est-il en cours ?
_BEESMAS_URL = "https://raw.githubusercontent.com/NatroTeam/.github/main/data/beesmas.txt"
_active = {"value": None, "t": 0}


def beesmas_active(cfg=None):
    """Comme Natro : l'équipe Natro publie « 1 » pendant Beesmas. Vérifié une fois par heure.
    Réglage « beesmas_mode » : Auto (ce fichier), On, Off."""
    mode = (cfg or {}).get("beesmas_mode", "Auto")
    if mode == "On":
        return True
    if mode == "Off":
        return False
    if time.time() - _active["t"] > 3600:
        _active["t"] = time.time()
        threading.Thread(target=_fetch, daemon=True).start()
    return bool(_active["value"])


def _fetch():
    try:
        with urllib.request.urlopen(_BEESMAS_URL, timeout=10) as r:
            _active["value"] = r.read().decode().strip() == "1"
    except Exception:  # noqa: BLE001
        pass


def fetch_now():
    _fetch()
    _active["t"] = time.time()
    return _active["value"]


# ------------------------------------------------------------------ ramassage après le E
def _jump(e, hold=0.5):
    e.kb.down(e.key("jump"))
    e.wait(hold)
    e.kb.up(e.key("jump"))


def _snake(e, times, long, side, first, second):
    for _ in range(times):
        e.nm_walk(long, first)
        e.nm_walk(side, second)
        e.nm_walk(long, "forward" if first == "back" else "back")
        e.nm_walk(side, second)


def loot_stockings(e):
    e.nm_walk(8, "forward")
    e.nm_walk(2.5, "back")
    e.nm_walk(3, "right")
    for side, back_by in (("right", 9), ("left", 6)):
        _jump(e)
        t = time.monotonic()
        e.nm_walk(3, side)
        e.wait(max(0.0, 0.6 - (time.monotonic() - t)))
        e.nm_walk(back_by, "left" if side == "right" else "right")


def loot_feast(e):
    e.tap("rot_left")
    e.nm_walk(3, "forward", "right")
    e.nm_walk(1, "right")
    _snake(e, 2, 5, 1.5, "back", "left")
    e.nm_walk(5, "back")


def recover_feast(e):
    """Vol de Natro trop long sous Sober (décembre 2026) : on atterrit dans le couloir en contrebas,
    environ 4,4 tuiles à droite du cercle rouge et 5,8 tuiles trop loin (mesuré sur la capture).
    On recule dans le couloir, on saute sur le rebord de gauche, puis on cherche le cercle.
    Renvoie True si le E a été pressé."""
    e.nm_walk(5.8, "back")
    e.nm_walk(3, "left")                           # collé au rebord, sinon le saut retombe avant
    e.kb.down(e.key("jump"))
    try:
        e.nm_walk(2, "left")
    finally:
        e.kb.up(e.key("jump"))
    e.wait(0.4)                                    # le temps de retomber sur le rebord
    for side, steps, then in (("left", 5, "back"), ("right", 5, "forward"), ("left", 5, None)):
        for _ in range(steps):
            e.wait(0.15)                           # le temps que le bouton s'affiche
            if e.press_e_if_prompt():
                return True
            f = e.frame()
            if f is not None and e.vision.cooldown_banner(f):
                return False                       # sur le cercle, mais pas encore prêt
            e.nm_walk(0.75, side)
        if then:
            e.nm_walk(1.5 if then == "back" else 3, then)
    return False


RECOVER = {"feast": recover_feast}


def loot_candles(e):
    e.nm_walk(4, "forward")
    e.nm_walk(6, "right")
    e.nm_walk(10, "left")


def loot_samovar(e):
    e.nm_walk(4, "forward", "right")
    e.nm_walk(1, "right")
    _snake(e, 3, 6, 1.25, "back", "left")
    e.nm_walk(6, "back")


def loot_lidart(e):
    e.nm_walk(3, "forward", "right")
    _snake(e, 2, 4.5, 1.25, "back", "left")
    e.nm_walk(4.5, "back")


def loot_honeystorm(e, from_snow_machine=False):
    """Après le Honeystorm : on balaie le champ de tokens, outil en main (clic maintenu)."""
    e.nm_walk(11, "forward")
    if not e.cfg.get("disable_tool_use", False):
        e.kb.down(BTN_LEFT)
    try:
        for _ in range(2):
            for _ in range(3):
                e.nm_walk(20, "left")
                e.nm_walk(3, "forward")
                e.nm_walk(20, "right")
                e.nm_walk(3, "forward")
            e.nm_walk(1.5, "forward")
            for _ in range(3):
                e.nm_walk(20, "left")
                e.nm_walk(3, "back")
                e.nm_walk(20, "right")
                e.nm_walk(3, "back")
    finally:
        e.kb.up(BTN_LEFT)


def snow_machine_to_honeystorm(e):
    """nm_Honeystorm(1) : depuis la Snow Machine on marche jusqu'au Honeystorm."""
    e.nm_walk(18, "left")
    e.nm_walk(7, "right")
    e.nm_walk(11, "forward")
    e.nm_walk(2, "left")
    e.wait(1)


LOOT = {"stockings": loot_stockings, "feast": loot_feast, "candles": loot_candles,
        "samovar": loot_samovar, "lidart": loot_lidart}


def wreath(e):
    """nm_Wreath : juste après le retour à pied (avant de chercher sa ruche), toutes les 30 min.
    Renvoie True si on y est allé : l'appelant revient alors à la ruche par un reset. Le retour à
    pied de Natro (4 arrière, 12 avant-droite, 24 gauche, 6 arrière-gauche) finissait coincé derrière
    une ruche, la caméra dans le noir : la ruche n'était pas trouvée et on faisait le reset de toute
    façon, 20 s plus tard (décembre 2026)."""
    st = e.cfg["collects"].setdefault("wreath", {"enabled": False, "last": 0})
    if not st.get("enabled") or time.time() - st.get("last", 0) <= 1800 or not beesmas_active(e.cfg):
        return False
    e.set_phase("Collecting: Honey Wreath")
    e.run_script("gtc", "wreath")
    if e.press_e_if_prompt():
        st["last"] = time.time()
        e.save_cfg()
        e.wait(4)
        e.nm_walk(1, "back")
        e.nm_walk(4.5, "back", "left")
        e.nm_walk(1, "left")
        for _ in range(3):
            e.nm_walk(6, "forward")
            e.nm_walk(1.25, "right")
            e.nm_walk(6, "back")
            e.nm_walk(1.25, "right")
        e.nm_walk(6, "forward")
        e.log("Collected: Honey Wreath.")
        e.stats.collects += 1
    return True

