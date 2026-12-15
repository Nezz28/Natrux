"""Patterns de récolte importés (communauté Natro Macro) : fichiers .ahk copiés dans patterns/.

Avant d'accepter un fichier, on le traduit puis on le joue « à blanc » (sans toucher au jeu) : une
fonction inconnue, une touche interdite ou une boucle sans fin est trouvée tout de suite, pas en plein
champ. On mesure aussi de combien le pattern décale le perso à chaque passage.
"""
import copy
import json
import math
import os
import re
import resource
import subprocess
import sys

from . import ahk, config, natro

MAX_SIZE = 200_000                # octets : un pattern fait quelques Ko
MAX_STEPS = 100_000
MAX_SECONDS = 30 * 60             # durée d'un passage simulé
DRIFT_WARN = 2.5                  # tuiles


class PatternError(Exception):
    pass


def game_keys(cfg):
    """Touches qu'un pattern importé peut utiliser : marcher, caméra, zoom, saut, E, Maj, objets."""
    names = ["forward", "back", "left", "right", "rot_left", "rot_right", "rot_up", "rot_down", "zoom_in",
             "zoom_out", "jump", "interact", "shift", "sprinkler"] + [f"slot{n}" for n in range(2, 8)]
    out = set()
    for n in names:
        if cfg["keys"].get(n):
            try:
                out.add(natro.code_of(cfg["keys"][n]))
            except Exception:  # noqa: BLE001
                pass
    return out


def clean_name(path):
    name = os.path.splitext(os.path.basename(path))[0]
    name = re.sub(r"[^\w +-]", " ", name, flags=re.ASCII)
    name = " ".join(name.split()).strip("-+ ")[:32].strip()
    if not name:
        raise PatternError("the file name has no usable letters, rename it first")
    if name.lower() in {p.lower() for p in natro.BUILTIN_PATTERNS}:
        name += " custom"
    return name


def _dry_engine(cfg):
    from . import macro

    class KB:
        def __init__(self):
            self.held = set()

        def down(self, c):
            self.held.add(c)

        def up(self, c):
            self.held.discard(c)

        def tap(self, c, hold=0):
            pass

    class Dry(macro.Engine):
        clock = 0.0

        def __init__(self):  # pylint: disable=super-init-not-called
            self.cfg = cfg
            self.kb = KB()
            self._down_at = {}
            self.vision = type("V", (), {"available": lambda s: True})()
            self.x = self.y = self.t = 0.0
            self.far = 0.0
            self.steps = 0
            self.speed = max(float(cfg["move_speed"]), 1.0)

        def check(self):
            self.steps += 1
            if self.steps > MAX_STEPS or self.t > MAX_SECONDS:
                raise PatternError("one pass never ends (endless loop)")

        def _move(self, tiles):
            self.check()
            h, k = self.kb.held, self.key
            dx = (k("right") in h) - (k("left") in h)
            dy = (k("forward") in h) - (k("back") in h)
            n = math.hypot(dx, dy) or 1
            self.x += dx / n * tiles
            self.y += dy / n * tiles
            self.far = max(self.far, math.hypot(self.x, self.y))
            self.t += 4 * tiles / self.speed

        def wait(self, seconds):
            self._move(max(float(seconds), 0) * self.speed / 4)

        def walk_time(self, tiles, haste_cap=0):
            self._move(max(float(tiles), 0))

        def send_ahk(self, text, delay_ms, variables=None):
            # sans l'attente minimale d'appui (vraie horloge) : elle fausserait la distance
            for m in re.finditer(r"\{(\S+)(?:\s+(\w+))?\}", text):
                self.check()
                if m[1].lower() == "click":
                    continue
                code, arg = natro.key_code(m[1], variables), (m[2] or "").lower()
                if arg == "down":
                    self.kb.down(code)
                elif arg == "up":
                    self.kb.up(code)

        def log(self, msg):
            pass

        dlog = log

        def warn_once(self, *_):
            pass

        def _no(self, *_a, **_k):
            raise PatternError("this is a path (it resets or uses the cannon), not a gather pattern")

        goto_cannon = reset_character = _no

    return Dry()


def analyse(source, cfg=None):
    """Joue un passage à blanc (taille M, largeur 3). Renvoie {"seconds", "drift", "reach"} en
    secondes et en tuiles, ou lève PatternError avec une raison lisible."""
    if re.search(r"%\w+%", source):
        raise PatternError("this pattern is for an old Natro version (AHK v1, before 1.0); "
                           "look for its updated version")
    cfg = copy.deepcopy(cfg if cfg is not None else config.load())
    try:
        fn, _ = ahk.compile_script(source, "pattern")
    except (ahk.AhkError, SyntaxError, IndexError, RecursionError) as exc:
        raise PatternError(f"Natrux can't read this script ({exc})") from None
    e = _dry_engine(cfg)
    k = cfg["keys"]
    ctx = natro.NatroCtx(e, e.natro_vars({
        "size": 1, "reps": 3, "facingcorner": 0, "TCFBKey": k["forward"], "AFCFBKey": k["back"],
        "TCLRKey": k["left"], "AFCLRKey": k["right"], "FieldName": "Sunflower", "FieldPattern": "custom"}))
    ctx.only_keys = game_keys(cfg)
    try:
        fn(ctx)
    except PatternError:
        raise
    except Exception as exc:  # noqa: BLE001  (script inconnu : tout peut arriver)
        raise PatternError(str(exc) or type(exc).__name__) from None
    if e.t < 0.2 and e.far < 0.1 and "click" not in source.lower():
        raise PatternError("it doesn't move or wait: this isn't a gather pattern")
    if e.kb.held & {e.key(a) for a in ("forward", "back", "left", "right")}:
        raise PatternError("it leaves a walking key held down at the end")
    return {"seconds": e.t, "drift": math.hypot(e.x, e.y), "reach": e.far}


def check_apart(source):
    """`analyse` dans un programme à part, limité en temps et en mémoire : un script absurde
    (calcul géant) ne peut donc pas figer la fenêtre de Natrux."""
    try:
        r = subprocess.run([sys.executable, "-m", "core.patterns"], input=source.encode("utf-8"),
                           capture_output=True, timeout=10, cwd=os.path.dirname(natro.NATRO_DIR))
        out = json.loads(r.stdout.decode("utf-8").strip().splitlines()[-1])
    except subprocess.TimeoutExpired:
        raise PatternError("one pass never ends") from None
    except (ValueError, IndexError, OSError):
        raise PatternError("the script crashed while being checked") from None
    if "error" in out:
        raise PatternError(out["error"])
    return out


def recommended(path):
    """Réglages conseillés par l'auteur : « default.json » à côté du .ahk (dépôt Paths-Patterns de
    Natro). Renvoie un réglage de champ, ou None. Tout est vérifié, le fichier vient d'internet."""
    try:
        file = os.path.join(os.path.dirname(path), "default.json")
        if os.path.getsize(file) > 20_000:
            return None
        with open(file, encoding="utf-8-sig") as f:
            d = json.load(f)
        stem = os.path.splitext(os.path.basename(path))[0]
        if str(d.get("Pattern", "")).lower() != stem.lower() or d.get("Name") not in config.FIELDS:
            return None
        slot = config.field_slot_from_defaults(d["Name"], True)

        def one_of(key, src, allowed):
            if d.get(src) in allowed:
                slot[key] = d[src]

        def number(key, src, lo, hi):
            if src in d:
                slot[key] = min(max(int(d[src]), lo), hi)
        one_of("size", "PatternSize", natro.SIZES)
        one_of("return_type", "ReturnType", natro.RETURN_TYPES)
        one_of("rotate_dir", "RotateDirection", natro.ROTATE_DIRS)
        one_of("sprinkler_loc", "SprinklerLoc", natro.SPRINKLER_LOCS)
        number("width", "PatternReps", 1, 9)
        number("rotate_times", "RotateTimes", 1, 4)
        number("sprinkler_dist", "SprinklerDist", 1, 10)
        number("gather_minutes", "UntilMins", 1, 240)
        number("bag_percent", "UntilPack", 10, 100)
        for key, src in (("drift_comp", "DriftCheck"), ("shiftlock", "PatternShift"),
                         ("invert_fb", "PatternInvertFB"), ("invert_lr", "PatternInvertLR")):
            if src in d:
                slot[key] = bool(int(d[src]))
        return slot
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def import_file(path):
    """Vérifie puis copie un .ahk dans patterns/. Renvoie (nom, analyse)."""
    if not path.lower().endswith(".ahk"):
        raise PatternError("choose a Natro pattern (.ahk file)")
    try:
        if os.path.getsize(path) > MAX_SIZE:
            raise PatternError("the file is too big for a pattern")
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            source = f.read()
    except OSError as exc:
        raise PatternError(f"can't open the file ({exc.strerror})") from None
    name = clean_name(path)
    info = check_apart(source)
    os.makedirs(natro.CUSTOM_PATTERNS_DIR, exist_ok=True)
    with open(os.path.join(natro.CUSTOM_PATTERNS_DIR, name + ".ahk"), "w", encoding="utf-8") as f:
        f.write(source)
    natro.refresh_patterns()
    return name, info


def delete(name):
    if natro.is_custom(name) and name in natro.custom_patterns():
        os.remove(os.path.join(natro.CUSTOM_PATTERNS_DIR, name + ".ahk"))
        natro.refresh_patterns()


def describe(info):
    txt = f"{info['seconds']:.0f} s per pass (size M), up to {info['reach']:.0f} tiles from its start"
    if info["drift"] >= DRIFT_WARN:
        txt += (f". Ends {info['drift']:.0f} tiles away: made for a corner (the walls stop you) or for Drift "
                "compensation")
    return txt


if __name__ == "__main__":                       # voir check_apart
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (6, 6))
    try:
        print(json.dumps(analyse(sys.stdin.buffer.read().decode("utf-8", "replace"))))
    except PatternError as err:
        print(json.dumps({"error": str(err)[:200]}))
