"""Données et contexte d'exécution des scripts Natro Macro (trajets, motifs)."""
import itertools
import json
import math
import os
import re
import time

from . import ahk
from .inputs import code_of

NATRO_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "natro")

with open(os.path.join(NATRO_DIR, "field_defaults.json"), encoding="utf-8") as _f:
    FIELD_DEFAULTS = json.load(_f)

FIELDS = list(FIELD_DEFAULTS)
BUILTIN_PATTERNS = sorted(f[:-4] for f in os.listdir(os.path.join(NATRO_DIR, "patterns")) if f.endswith(".ahk"))
# patterns importés par le joueur (communauté Natro) : dossier patterns/ à côté de main.py
CUSTOM_PATTERNS_DIR = os.path.join(os.path.dirname(NATRO_DIR), "patterns")
PATTERNS = []


def custom_patterns():
    try:
        return sorted(f[:-4] for f in os.listdir(CUSTOM_PATTERNS_DIR) if f.lower().endswith(".ahk"))
    except OSError:
        return []


def refresh_patterns():
    """Met à jour PATTERNS sur place : ceux de Natro, puis ceux du joueur."""
    names = {p.lower() for p in BUILTIN_PATTERNS}
    PATTERNS[:] = BUILTIN_PATTERNS + [p for p in custom_patterns() if p.lower() not in names]
    for key in [k for k in list(_CACHE) if k[0] == "pattern"]:
        del _CACHE[key]


def is_custom(name):
    return name not in BUILTIN_PATTERNS


def pattern_path(name):
    return os.path.join(CUSTOM_PATTERNS_DIR if is_custom(name) else os.path.join(NATRO_DIR, "patterns"),
                        f"{name}.ahk")
SIZES = {"XS": 0.25, "S": 0.5, "M": 1, "L": 1.5, "XL": 2}
SPRINKLER_LOCS = ["Center", "Upper Left", "Upper", "Upper Right", "Right",
                  "Lower Right", "Lower", "Lower Left", "Left"]
SPRINKLER_TYPES = ["None", "Basic", "Silver", "Golden", "Diamond", "Supreme"]
ROTATE_DIRS = ["None", "Left", "Right"]
RETURN_TYPES = ["Walk", "Reset", "Whirligig"]   # Whirligig : nm WhirligigReturn de Natro (touche hotbar)
MOVE_METHODS = ["Cannon", "Walk"]

# Dimensions des champs pour placer l'arroseur (nm_setSprinkler), en ms à vitesse 18
FIELD_DIMS = {
    "sunflower": (1250, 2000), "dandelion": (2500, 1000), "mushroom": (1250, 1750),
    "blue flower": (2750, 750), "clover": (2000, 1500), "spider": (2000, 2000),
    "strawberry": (1500, 2000), "bamboo": (3000, 1250), "pineapple": (1750, 3000),
    "stump": (1500, 1500), "cactus": (1500, 2500), "pumpkin": (1500, 2500),
    "pine tree": (2500, 1750), "rose": (2500, 1500), "mountain top": (2250, 1500),
    "pepper": (1500, 2250), "coconut": (1500, 2250),
}

# Trajet depuis le point de réapparition commun jusqu'à la ruche (slotMove)
SLOT_MOVE = {
    1: [(("Right",), 4), (("Right", "Fwd"), 20)],
    2: [(("Fwd", "Right"), 13), (("Fwd",), 6)],
    3: [(("Fwd",), 20), (("Back",), 4)],
    4: [(("Left", "Fwd"), 13), (("Fwd",), 6)],
    5: [(("Left",), 4), (("Left", "Fwd"), 20)],
    6: [(("Left", "Fwd"), 12), (("Left",), 13), (("Left", "Fwd"), 10)],
}

# Collectes de Natro : (id du trajet gtc, nom, recharge en secondes)
COLLECTS = [
    ("clock", "Wealth Clock", 3600),
    ("honeydis", "Honey Dispenser", 3600),
    ("treatdis", "Treat Dispenser", 3600),
    ("blueberrydis", "Blueberry Dispenser", 14400),
    ("strawberrydis", "Strawberry Dispenser", 14400),
    ("coconutdis", "Coconut Dispenser", 14400),
    ("gluedis", "Glue Dispenser", 79200),
    ("royaljellydis", "Royal Jelly Dispenser", 79200),
    ("antpass", "Ant Pass", 7200),
    ("robopass", "Robo Pass", 79200),
]
# Boosters (trajets gtb) : (id, nom, recharge, déplacement après activation)
BOOSTERS = [
    ("blue", "Blue Field Booster", 2700, "Right"),
    ("red", "Red Field Booster", 2700, "Back"),
    ("mountain", "Mountain Top Booster", 2700, "Left"),
]


def path_id(field):
    return field.lower().replace(" ", "")


# ---------------------------------------------------------------- scripts
_CACHE = {}


def script(kind, name):
    """Compile (une fois) natro/paths/<kind>-<name>.ahk ou natro/patterns/<name>.ahk."""
    key = (kind, name.lower())
    if key not in _CACHE:
        if kind == "pattern":
            path = pattern_path(name)
        else:
            folder = os.path.join(NATRO_DIR, "paths")
            wanted = f"{kind}-{name}.ahk".lower()
            try:
                match = [f for f in os.listdir(folder) if f.lower() == wanted]
            except OSError:                      # dossier natro/paths absent (téléchargement incomplet)
                return None
            if not match:
                return None
            path = os.path.join(folder, match[0])
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            fn, _ = ahk.compile_script(f.read(), os.path.basename(path))
        _CACHE[key] = fn
    return _CACHE[key]


refresh_patterns()


def has_script(kind, name):
    try:
        return script(kind, name) is not None
    except ahk.AhkError:
        return False


# ---------------------------------------------------------------- touches
EXTENDED = {0x149: "KEY_PAGEUP", 0x151: "KEY_PAGEDOWN", 0x148: "KEY_UP", 0x150: "KEY_DOWN",
            0x14B: "KEY_LEFT", 0x14D: "KEY_RIGHT", 0x11C: "KEY_KPENTER", 0x147: "KEY_HOME",
            0x14F: "KEY_END", 0x152: "KEY_INSERT", 0x153: "KEY_DELETE"}
NAMED = {"space": "KEY_SPACE", "enter": "KEY_ENTER", "esc": "KEY_ESC", "escape": "KEY_ESC",
         "shift": "KEY_LEFTSHIFT", "lshift": "KEY_LEFTSHIFT", "rshift": "KEY_RIGHTSHIFT",
         "tab": "KEY_TAB", "pgup": "KEY_PAGEUP", "pgdn": "KEY_PAGEDOWN", "up": "KEY_UP",
         "down": "KEY_DOWN", "left": "KEY_LEFT", "right": "KEY_RIGHT", ",": "KEY_COMMA",
         ".": "KEY_DOT", "ctrl": "KEY_LEFTCTRL", "alt": "KEY_LEFTALT", "backspace": "KEY_BACKSPACE"}


def key_code(name, variables=None):
    """'sc011' / 'KEY_W' / 'space' / 'e' / 'FwdKey' -> code evdev."""
    n = name.strip()
    low = n.lower()
    if low.startswith("key_"):
        return code_of(n.upper())
    m = re.fullmatch(r"sc([0-9a-f]{3})", low)
    if m:
        v = int(m.group(1), 16)
        return code_of(EXTENDED[v]) if v >= 0x100 else v
    if low in NAMED:
        return code_of(NAMED[low])
    if len(low) == 1 and (low.isalnum()):
        return code_of("KEY_" + low.upper())
    if re.fullmatch(r"f\d{1,2}", low):
        return code_of("KEY_" + low.upper())
    if variables and low in variables:      # ex. "{FwdKey down}" écrit tel quel dans un trajet
        return key_code(str(variables[low]))
    raise KeyError(name)


class CIStr(str):
    """Chaîne comparée sans tenir compte de la casse (comme AHK)."""

    def __eq__(self, other):
        return isinstance(other, str) and self.lower() == other.lower()

    def __ne__(self, other):
        return not self.__eq__(other)

    def __hash__(self):
        return hash(self.lower())


class NatroCtx:
    """Objet `_c` vu par les scripts Natro traduits."""

    def __init__(self, engine, variables):
        self._e = engine
        self._v = {k.lower(): (CIStr(v) if isinstance(v, str) else v) for k, v in variables.items()}
        self._keydelay = float(engine.cfg.get("key_delay", 20))

    def __getattr__(self, name):
        v = self.__dict__.get("_v", {})
        if name in v:
            return v[name]
        raise AttributeError(f"unknown Natro variable: {name}")

    # --- utilitaires AHK ---
    @staticmethod
    def s(x):
        return x if isinstance(x, str) else (f"{x:g}" if isinstance(x, float) else str(x))

    @staticmethod
    def eq(a, b):
        if isinstance(a, str) and isinstance(b, str):
            return a.lower() == b.lower()
        try:
            return float(a) == float(b)
        except (TypeError, ValueError):
            return a == b

    sqrt = staticmethod(math.sqrt)
    floor = staticmethod(math.floor)
    ceil = staticmethod(math.ceil)

    @staticmethod
    def mod(a, b):
        return math.fmod(a, b)

    @staticmethod
    def round(x, n=0):
        return round(x, int(n)) if n else int(round(x))

    @staticmethod
    def filetime():
        return int(time.time() * 1e7)

    @staticmethod
    def iterate(x):
        return list(x)

    def count(self):
        """Boucle sans fin d'un script : F2 / F3 doivent rester possibles à chaque tour."""
        for n in itertools.count(1):
            self._e.check()
            yield n

    def times(self, n):
        for i in range(1, int(n) + 1):
            self._e.check()
            yield i

    @property
    def a_keydelay(self):
        return self._keydelay

    # --- actions ---
    def setkeydelay(self, ms=None, *_):
        if ms is not None and ms != -1:
            self._keydelay = float(ms)

    def sleep(self, ms):
        self._e.wait(max(float(ms), 0) / 1000)

    def walk(self, tiles, haste_cap=0):
        self._e.walk_time(tiles, haste_cap)

    def nm_walk(self, tiles, k1, k2=0):
        codes = [key_code(k1, self._v)] + ([key_code(k2, self._v)] if k2 else [])
        if self.only_keys is not None and not set(codes) <= self.only_keys:
            raise ahk.AhkError("key not allowed in an imported pattern")
        try:
            for c in codes:
                self._e.kb.down(c)
            self._e.walk_time(tiles)
        finally:
            for c in codes:
                self._e.kb.up(c)

    def send(self, text, event=False):
        # Chez Natro, Send passe en mode « Event » (le script principal a un hook clavier) : le
        # délai de SetKeyDelay compte donc aussi pour Send, pas seulement pour SendEvent. Sans ça,
        # les « SetKeyDelay 150+… » des trajets (ex. les 4 rotations avant le canon depuis
        # Pine Tree) partaient à 10 ms d'écart et Roblox en ratait : mauvaise direction.
        if self.only_keys is not None:
            self._check_keys(str(text))
        self._e.send_ahk(str(text), self._keydelay, self._v)

    # Pattern importé : seulement les touches du jeu. Sans ça, un fichier piégé pourrait taper du
    # texte ou un raccourci (chat, terminal…) quand Roblox tourne sur le bureau.
    only_keys = None

    def _check_keys(self, text):
        for m in re.finditer(r"\{([^}]+)\}|([^{}\s])", text):
            name = m[1].split()[0] if m[1] and m[1].split() else m[2]
            if not name or name.lower() == "click":
                continue
            try:
                code = key_code(name, self._v)
            except KeyError:
                raise ahk.AhkError(f"unknown key: {name}") from None
            if code not in self.only_keys:
                raise ahk.AhkError(f"key not allowed in an imported pattern: {name}")

    def nm_camerarotation(self, direction, count=1):
        """nm_CameraRotation(Dir, count) de Natro 1.0.0.3 : tourne la caméra."""
        key = self._v.get("rot" + str(direction).lower())
        if key is None:
            raise ahk.AhkError(f"unknown camera direction: {direction}")
        self.send(f"{{{key} {int(count)}}}")

    def send_event(self, text):
        self.send(text, event=True)

    def nm_gotoramp(self):
        self._e.record_start("cannon", 40)      # gardé seulement si le canon est raté (debug_cannon.gif)
        self.nm_walk(5, self._v["fwdkey"])
        self.nm_walk(9.2 * int(self._v["hiveslot"]) - 4, self._v["rightkey"])

    def nm_gotocannon(self):
        self._e.goto_cannon(self)

    def nm_reset(self):
        self._e.reset_character(convert=False)
