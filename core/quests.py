"""Quêtes répétables, reprises de Natro Macro : Black Bear, Polar Bear, Bucko Bee, Riley Bee.

Comme Natro :
1. on ouvre le journal des quêtes et on cherche l'en-tête du PNJ (images de Natro) ;
2. on lit le titre de la quête en cours et la couleur de chaque barre d'objectif ;
3. quête finie (ou aucune quête) → on va voir le PNJ (trajet gtq de Natro), E, on passe le dialogue ;
4. sinon on choisit le champ du premier objectif à faire et la macro va y récolter.

Objectifs gérés : récolter dans un champ ou une couleur (rouge / bleu / blanc / n'importe où),
tuer des monstres (en récoltant dans leur champ : les abeilles les attaquent), prendre un
booster bleu / rouge, nourrir une abeille (juste ce qu'il manque), Ant Challenge.
"""
import re
import time

from . import config as C
from .vision import find, template

# Quêtes de Natro Macro (natro_macro.ahk : PolarBear, BlackBear, BuckoBee, RileyBee).
# Chaque objectif : (numéro de la barre dans le journal, action, cible).
QUESTS = {
    "polar": {
        "Aromatic Pie": [(3, "Kill", "Mantis"), (4, "Kill", "Ladybugs"), (1, "Collect", "Rose"), (2, "Collect", "Pine Tree")],
        "Beetle Brew": [(3, "Kill", "Ladybugs"), (4, "Kill", "RhinoBeetles"), (1, "Collect", "Pineapple"), (2, "Collect", "Dandelion")],
        "Candied Beetles": [(3, "Kill", "RhinoBeetles"), (1, "Collect", "Strawberry"), (2, "Collect", "Blue Flower")],
        "Exotic Salad": [(1, "Collect", "Cactus"), (2, "Collect", "Rose"), (3, "Collect", "Blue Flower"), (4, "Collect", "Clover")],
        "Extreme Stir-Fry": [(6, "Kill", "Werewolf"), (5, "Kill", "Scorpions"), (4, "Kill", "Spider"), (1, "Collect", "Cactus"), (2, "Collect", "Bamboo"), (3, "Collect", "Dandelion")],
        "High Protein": [(4, "Kill", "Spider"), (3, "Kill", "Scorpions"), (2, "Kill", "Mantis"), (1, "Collect", "Sunflower")],
        "Ladybug Poppers": [(2, "Kill", "Ladybugs"), (1, "Collect", "Blue Flower")],
        "Mantis Meatballs": [(2, "Kill", "Mantis"), (1, "Collect", "Pine Tree")],
        "Prickly Pears": [(1, "Collect", "Cactus")],
        "Pumpkin Pie": [(3, "Kill", "Mantis"), (1, "Collect", "Pumpkin"), (2, "Collect", "Sunflower")],
        "Scorpion Salad": [(2, "Kill", "Scorpions"), (1, "Collect", "Rose")],
        "Spiced Kebab": [(3, "Kill", "Werewolf"), (1, "Collect", "Clover"), (2, "Collect", "Bamboo")],
        "Spider Pot-Pie": [(2, "Kill", "Spider"), (1, "Collect", "Mushroom")],
        "Spooky Stew": [(4, "Kill", "Werewolf"), (3, "Kill", "Spider"), (1, "Collect", "Spider"), (2, "Collect", "Mushroom")],
        "Strawberry Skewers": [(3, "Kill", "Scorpions"), (1, "Collect", "Strawberry"), (2, "Collect", "Bamboo")],
        "Teriyaki Jerky": [(3, "Kill", "Werewolf"), (1, "Collect", "Pineapple"), (2, "Collect", "Spider")],
        "Thick Smoothie": [(1, "Collect", "Strawberry"), (2, "Collect", "Pumpkin")],
        "Trail Mix": [(1, "Collect", "Sunflower"), (2, "Collect", "Pineapple"), (1, "Collect", "Pineapple"), (2, "Collect", "Strawberry"), (3, "Kill", "RhinoBeetles")],
        "Mashed Blooms": [(1, "Collect", "Pumpkin"), (2, "Collect", "Spider"), (3, "Collect", "Bamboo"), (4, "Kill", "Spider")],
        "Petal Tabbouleh": [(1, "Collect", "Pineapple"), (2, "Collect", "Strawberry"), (3, "Kill", "RhinoBeetles")],
    },
    "black": {
        "Just White": [(1, "Collect", "White")],
        "Just Red": [(1, "Collect", "Red")],
        "Just Blue": [(1, "Collect", "Blue")],
        "A Bit Of Both": [(1, "Collect", "Red"), (2, "Collect", "Blue")],
        "Any Pollen": [(1, "Collect", "Any")],
        "The Whole Lot": [(1, "Collect", "Red"), (2, "Collect", "Blue"), (3, "Collect", "White")],
        "Between The Bamboo": [(2, "Collect", "Bamboo"), (1, "Collect", "Blue")],
        "Play In The Pumpkins": [(2, "Collect", "Pumpkin"), (1, "Collect", "White")],
        "Plundering Pineapples": [(2, "Collect", "Pineapple"), (1, "Collect", "Any")],
        "Stroll In The Strawberries": [(2, "Collect", "Strawberry"), (1, "Collect", "Red")],
        "Mid-Level Mission": [(1, "Collect", "Spider"), (2, "Collect", "Strawberry"), (3, "Collect", "Bamboo")],
        "Blue Flower Bliss": [(1, "Collect", "Blue Flower")],
        "Delve Into Dandelions": [(1, "Collect", "Dandelion")],
        "Fun In The Sunflowers": [(1, "Collect", "Sunflower")],
        "Mission For Mushrooms": [(1, "Collect", "Mushroom")],
        "Leisurely Lowlands": [(1, "Collect", "Sunflower"), (2, "Collect", "Dandelion"), (3, "Collect", "Mushroom"), (4, "Collect", "Blue Flower")],
        "Triple Trek": [(1, "Collect", "Mountain Top"), (2, "Collect", "Pepper"), (3, "Collect", "Coconut")],
        "Pepper Patrol": [(1, "Collect", "Pepper")],
    },
    "bucko": {
        "Abilities": [(1, "Collect", "Any")],
        "Bamboo": [(1, "Collect", "Bamboo")],
        "Bombard": [(4, "Get", "Ant"), (3, "Get", "Ant"), (2, "Kill", "RhinoBeetles"), (1, "Collect", "Any")],
        "Booster": [(2, "Get", "BlueBoost"), (1, "Collect", "Any")],
        "Clean-Up": [(1, "Collect", "Blue Flower"), (2, "Collect", "Bamboo"), (3, "Collect", "Pine Tree")],
        "Extraction": [(1, "Collect", "Clover"), (2, "Collect", "Cactus"), (3, "Collect", "Pumpkin")],
        "Flowers": [(1, "Collect", "Blue Flower")],
        "Goo": [(1, "Collect", "Blue")],
        "Medley": [(2, "Collect", "Bamboo"), (3, "Collect", "Pine Tree"), (1, "Collect", "Any")],
        "Picnic": [(5, "Get", "Ant"), (4, "Get", "Ant"), (3, "Feed", "Blueberry"), (1, "Collect", "Blue Flower"), (2, "Collect", "Blue")],
        "Pine Trees": [(1, "Collect", "Pine Tree")],
        "Pollen": [(1, "Collect", "Blue")],
        "Scavenge": [(1, "Collect", "Blue"), (3, "Collect", "Blue"), (2, "Collect", "Any")],
        "Skirmish": [(2, "Kill", "RhinoBeetles"), (1, "Collect", "Blue Flower")],
        "Tango": [(3, "Kill", "Mantis"), (1, "Collect", "Blue"), (2, "Collect", "Any")],
        "Tour": [(5, "Kill", "Mantis"), (4, "Kill", "RhinoBeetles"), (1, "Collect", "Blue Flower"), (2, "Collect", "Bamboo"), (3, "Collect", "Pine Tree")],
        "Petals": [(1, "Collect", "Pine Tree"), (2, "Collect", "Clover"), (3, "Collect", "Pineapple")],
    },
    "riley": {
        "Abilities": [(1, "Collect", "Any")],
        "Booster": [(2, "Get", "RedBoost"), (1, "Collect", "Any")],
        "Clean-Up": [(1, "Collect", "Mushroom"), (2, "Collect", "Strawberry"), (3, "Collect", "Rose")],
        "Extraction": [(1, "Collect", "Clover"), (2, "Collect", "Cactus"), (3, "Collect", "Pumpkin")],
        "Goo": [(1, "Collect", "Red")],
        "Medley": [(2, "Collect", "Strawberry"), (3, "Collect", "Rose"), (1, "Collect", "Any")],
        "Mushrooms": [(1, "Collect", "Mushroom")],
        "Picnic": [(4, "Get", "Ant"), (3, "Feed", "Strawberry"), (1, "Collect", "Mushroom"), (2, "Collect", "Strawberry")],
        "Pollen": [(1, "Collect", "Red")],
        "Rampage": [(3, "Get", "Ant"), (2, "Kill", "Ladybugs"), (1, "Kill", "All")],
        "Roses": [(1, "Collect", "Rose")],
        "Scavenge": [(1, "Collect", "Red"), (3, "Collect", "Strawberry"), (2, "Collect", "Any")],
        "Skirmish": [(2, "Kill", "Ladybugs"), (1, "Collect", "Mushroom")],
        "Strawberries": [(1, "Collect", "Strawberry")],
        "Tango": [(3, "Kill", "Scorpions"), (1, "Collect", "Red"), (2, "Collect", "Any")],
        "Tour": [(5, "Kill", "Scorpions"), (4, "Kill", "Ladybugs"), (1, "Collect", "Mushroom"), (2, "Collect", "Strawberry"), (3, "Collect", "Rose")],
        "Petals": [(1, "Collect", "Strawberry"), (2, "Collect", "Clover"), (3, "Collect", "Spider")],
    },
}

GIVERS = {
    # id : (nom affiché, images de l'en-tête dans le journal, trajet gtq)
    "polar": ("Polar Bear", ["polar_bear", "polar_bear2", "polar_bear3"], "polar"),
    "black": ("Black Bear", ["black_bear"] + [f"black_bear{i}" for i in range(2, 7)], "black"),
    "bucko": ("Bucko Bee", ["bucko", "bucko2"], "bucko"),
    "riley": ("Riley Bee", ["riley", "riley2"], "riley"),
}
ORDER = ["polar", "black", "bucko", "riley"]          # même ordre que nm_QuestRotate

BLACK_COOLDOWN = 3600                                  # Natro : 1 h entre deux quêtes du Black Bear

# Barres d'objectifs (Natro : QuestBarGapSize, QuestBarSize, QuestBarInset)
BAR_GAP, BAR_SIZE, BAR_INSET = 10, 50, 16
INCOMPLETE = [0xF46C55, 0x6EFF60]
COMPLETE = [0x87D58B]                                 # barre verte « Complete! »
NEUTRAL = [0x96C3DE, 0xE5F0F7, 0x1B2A35]               # bordure, barre de titre, texte
COLOR_TOL = 12

# Monstres : temps de réapparition (nm_Bugrun) et champs où ils apparaissent
MOBS = {
    "Ladybugs": (330, ["Strawberry", "Mushroom", "Clover"]),
    "RhinoBeetles": (330, ["Blue Flower", "Clover", "Bamboo", "Pineapple"]),
    "Spider": (1830, ["Spider"]),
    "Mantis": (1230, ["Pineapple", "Pine Tree"]),
    "Scorpions": (1230, ["Rose"]),
    "Werewolf": (3600, ["Pumpkin"]),
}
MOBS["All"] = MOBS["Ladybugs"]


def color_field(color, bees):
    """Champ choisi par Natro pour une couleur de pollen, selon le nombre d'abeilles."""
    if color == "red":
        return "Pepper" if bees >= 35 else "Rose" if bees >= 15 else "Strawberry" if bees >= 5 else "Mushroom"
    if color == "blue":
        return "Pine Tree" if bees >= 15 else "Bamboo" if bees >= 5 else "Blue Flower"
    if color == "white":
        return "Pineapple" if bees >= 10 else "Spider" if bees >= 5 else "Sunflower"
    return None


BAR_RIGHT = 290           # près du bout droit d'une barre (elle va de x≈24 à x≈310)
RED = [0xF46C55]


def _green(rgb):
    """Vert vif : une barre finie clignote entre plusieurs verts (Beesmas 2026), et la partie déjà faite
    d'une barre en cours est verte aussi (#6EFF60)."""
    r, g, b = (int(v) for v in rgb[:3])
    return g >= 180 and g - r >= 50 and g - b >= 30


def _red(rgb):
    """Rouge d'une barre pas finie (#F46C55), même un peu teinté par l'image."""
    r, g, b = (int(v) for v in rgb[:3])
    return r >= 190 and r - g >= 90 and r - b >= 100


def bar_state(f, y, x=BAR_INSET + 10):
    """État d'une barre d'objectif à la hauteur y : "todo", "done" ou "unknown" (pas une barre).
    Le bout droit dit si c'est fini : encore du rouge = pas fini, même si le début est vert."""
    left = f[y, x, :3]
    right = f[y, min(BAR_RIGHT, f.shape[1] - 1), :3]
    if _red(right) or _near(left, RED):
        return "todo"
    if _near(left, NEUTRAL):
        return "unknown"
    if _green(left) or _green(right) or _near(left, COMPLETE):
        return "done"
    return "todo" if _near(left, INCOMPLETE) else "done"


def _near(rgb, colors):
    for c in colors:
        if all(abs(int(rgb[i]) - ((c >> (16 - 8 * i)) & 255)) <= COLOR_TOL for i in range(3)):
            return True
    return False


def _t(name):
    return template("quests/" + name)


UNREADABLE = "unreadable"     # journal pas lisible : on ne sait pas s'il y a une quête


class QuestManager:
    def __init__(self, engine):
        self.e = engine
        self.cfg = engine.cfg
        self.menu_open = False
        self.last_prog = {}
        self._fed = {}

    # ------------------------------------------------------------ réglages
    def qcfg(self, giver):
        q = self.cfg.setdefault("quests", {})
        return q.setdefault(giver, {"enabled": False, "progress": "", "last": 0})

    def enabled(self):
        return [g for g in ORDER if self.qcfg(g).get("enabled")]

    # ------------------------------------------------------------ écran
    def frame(self):
        f = self.e.frame()
        if f is None:
            raise RuntimeError("no screen capture")
        return f

    def sub(self, f, x, y, w, h):
        return self.e.vision.sub(f, x, y, w, h)

    def oy(self, f):
        return self.e.vision.oy(f)

    def _questlog_open(self, f):
        """Journal ouvert : l'icône de Natro (ancien menu) ou le titre « Quest Menu » (Beesmas 2026).
        Le menu est un peu transparent : si l'image du titre ne colle pas, on lit le texte."""
        oy = self.oy(f)
        if find(self.sub(f, 0, oy + 72, 350, 80), _t("questlog"), 2) is not None:
            return True
        top = self.sub(f, 0, oy, 400, 260)
        if find(top, _t("questmenu"), 30) is not None:
            return True
        from PIL import Image
        from . import report
        if not report.ocr_available():
            return False
        txt = report.ocr_text(Image.fromarray(top.clip(0, 255).astype("uint8")), 6).lower()
        return "quest menu" in " ".join(txt.split())

    def open_questlog(self):
        """nm_OpenMenu("questlog") : clic sur l'icône du journal (2e icône en haut à gauche)."""
        for _ in range(10):
            f = self.frame()
            oy = self.oy(f)
            if self._questlog_open(f):
                self.menu_open = True
                return True
            self.e.click_at(85, oy + 120)
            self.e.mouse_move(350, oy + 100)
            self.e.wait(0.5)
        self.e.warn_once("questlog", "Couldn't open the quest log (top-left menu).")
        return False

    def close_questlog(self):
        for _ in range(10):
            f = self.frame()
            oy = self.oy(f)
            if not self._questlog_open(f):
                break
            self.e.click_at(85, oy + 120)
            self.e.mouse_move(350, oy + 100)
            self.e.wait(0.5)
        self.menu_open = False

    def _find_header(self, f, giver):
        H = f.shape[0]
        top, bottom = 150, max(560, H - 100)
        area = self.sub(f, 0, top, 310, bottom - top)
        for name in GIVERS[giver][1]:
            pos = find(area, _t(name), 50)
            if pos:
                return pos[1] + top
        return None

    def _log_strip(self, f):
        oy = self.oy(f)
        return self.sub(f, 30, oy + 180, 30, 400).copy()

    def _find_header_ocr(self, f, giver):
        """Si l'image de Natro ne correspond pas : on lit le texte du journal et on cherche le nom
        du PNJ (« Polar Bear », « Black Bear »…). Renvoie le y de l'en-tête ou None."""
        from PIL import Image
        from . import report
        if not report.ocr_available():
            return None
        H = f.shape[0]
        top, bottom = 150, max(560, H - 100)
        area = self.sub(f, 0, top, 310, bottom - top)
        words = report.ocr_words(Image.fromarray(area.clip(0, 255).astype("uint8")))
        first, second = (GIVERS[giver][0].lower().split() + [""])[:2]
        for i, (w, x, y, ww, hh) in enumerate(words):
            if w.lower().strip(":.,") == first and i + 1 < len(words) \
                    and words[i + 1][0].lower().strip(":.,").startswith(second[:4]):
                self.e.dlog(f"Quest log: “{GIVERS[giver][0]}” read at y={y + top}")
                return y + top
        return None

    def scroll_to_header(self, giver):
        """Fait défiler le journal, doucement, jusqu'à l'en-tête du PNJ (Polar Bear, Black Bear,
        Bucko, Riley). On prend le temps : un cran à la fois, et on ne conclut « bas du journal »
        qu'après deux images identiques de suite. Renvoie (image, y) ou (None, None)."""
        prev, same = None, 0
        for i in range(90):
            f = self.frame()
            y = self._find_header(f, giver)
            if y is None and i % 3 == 0:       # lecture du texte : un peu lente, pas à chaque cran
                y = self._find_header_ocr(f, giver)
            if y is not None:
                return f, y
            oy = self.oy(f)
            if i == 0:                         # tout en haut d'abord
                self.e.scroll_at(30, oy + 200, 50)
                self.e.wait(0.6)
                prev = self._log_strip(self.frame())
                continue
            self.e.scroll_at(30, oy + 200, -1)
            self.e.wait(0.7)
            strip = self._log_strip(self.frame())
            if prev is not None and strip.shape == prev.shape and abs(strip - prev).max() <= 50:
                same += 1
                if same >= 2:
                    f = self.frame()           # dernière chance, en lisant le texte
                    y = self._find_header(f, giver) or self._find_header_ocr(f, giver)
                    return (f, y) if y is not None else (None, None)
            else:
                same = 0
            prev = strip
        return None, None

    def ocr_title(self, f, start, giver):
        """Les petites images des titres viennent de Natro (Windows) : sous Sober le texte est
        rendu un peu autrement et la comparaison échoue. On lit alors le titre (OCR) et on prend
        la quête connue au nom le plus proche."""
        import difflib
        from PIL import Image
        from . import report
        if not report.ocr_available():
            return None
        top = max(0, start - 34)
        area = f[top:start, 0:306]
        if area.size == 0:
            return None
        txt = " ".join(report.ocr_text(Image.fromarray(area.clip(0, 255).astype("uint8")), 7).split())
        names = list(QUESTS[giver])
        low = {n.lower(): n for n in names}
        hit = difflib.get_close_matches(txt.lower(), list(low), n=1, cutoff=0.6)
        if not hit:      # le titre peut être collé à d'autres mots : on cherche chaque nom dedans
            hit = [k for k in low if k in txt.lower()][:1]
        self.e.dlog(f"Quest title read: {txt!r} → {low[hit[0]] if hit else 'no match'}")
        return low[hit[0]] if hit else None

    # ------------------------------------------------------------ lecture d'une quête
    def read(self, giver):
        """nm_*QuestProg : renvoie {"name", "steps": [(n, action, cible, état)]} ou None."""
        if not self.open_questlog():
            self.e.warn_once("qopen", "Quests: couldn't open the quest log.")
            self.e.debug_shot("quest_log")
            return UNREADABLE
        f, head_y = self.scroll_to_header(giver)
        if f is None:
            # le bloc « Polar Bear » n'a pas été trouvé en faisant défiler le journal
            self.e.warn_once("qhead" + giver, f"{GIVERS[giver][0]}: not found in the quest log.")
            self.e.debug_shot(f"quest_{giver}")
            return None
        H = f.shape[0]
        self.e.mouse_move(350, self.oy(f) + 100)
        self.e.wait(0.3)
        f = self.frame()
        head_y = self._find_header(f, giver) or head_y
        gap = find(self.sub(f, 0, head_y, 306, H - head_y), _t("questbargap"), 5)
        if gap is None:
            self.e.warn_once("qgap" + giver, f"{GIVERS[giver][0]}: quest bars not found in the quest log.")
            self.e.debug_shot(f"quest_{giver}")
            return UNREADABLE
        start = head_y + gap[1]
        title_area = self.sub(f, 0, start - 30, 306, 30)
        quest = next((n for n in QUESTS[giver] if find(title_area, _t(n.lower()), 10)), None)
        if quest is None:
            quest = self.ocr_title(f, start, giver)
        if quest is None:
            # Le nom n'est pas lu (sans tesseract, les titres de Natro ne collent pas sous Sober).
            # On sait quand même qu'il y a une quête : on lit ses barres, une par une.
            from . import report
            hint = "" if report.ocr_available() else " Install tesseract (sudo dnf install tesseract) so Natrux can read it."
            self.e.warn_once("qname" + giver, f"{GIVERS[giver][0]}: quest name not recognized, reading its bars only.{hint}")
            self.e.debug_shot(f"quest_{giver}")
            out, y = [], start
            for n in range(1, 9):
                if not find(self.sub(f, BAR_INSET, y, 300, BAR_GAP + 1), _t("questbargap"), 5):
                    break
                py = y + BAR_GAP + 5
                if py >= H:
                    break
                rgb = f[py, BAR_INSET + 10, :3]
                if not (_near(rgb, INCOMPLETE) or _near(rgb, COMPLETE) or _green(rgb)):
                    break                      # plus une barre : l'en-tête de la quête suivante
                state = bar_state(f, py)
                out.append((n, "Objective", str(n), state))
                y += BAR_SIZE
            return {"name": None, "steps": out}
        steps = QUESTS[giver][quest]
        # toute la quête doit être visible (sinon on descend un peu)
        for _ in range(5):
            found, y = 0, start
            for _s in steps:
                if find(self.sub(f, BAR_INSET, y, 300, BAR_GAP + 1), _t("questbargap"), 5):
                    found += 1
                    y += BAR_SIZE
                else:
                    break
            if found >= len(steps):
                break
            oy = self.oy(f)
            self.e.scroll_at(30, oy + 225, -1)
            self.e.mouse_move(350, oy + 100)
            self.e.wait(0.5)
            f = self.frame()
            hy = self._find_header(f, giver)
            g2 = find(self.sub(f, 0, hy, 306, H - hy), _t("questbargap"), 5) if hy is not None else None
            start = hy + g2[1] if g2 else start - 150
        out = []
        for n, action, where in steps:
            x, y = BAR_INSET + 10, BAR_SIZE * (n - 1) + start + BAR_GAP + 5
            if 0 <= y < H:
                state = bar_state(f, y, x)
            else:
                state = "unknown"
            out.append((n, action, where, state))
        return {"name": quest, "steps": out}

    def show(self, giver, prog, note=""):
        """Texte affiché dans l'onglet Quests."""
        if prog is None:
            text = note or "No quest found"
        else:
            labels = {"todo": "to do", "done": "done", "unknown": "?"}
            if prog["name"] is None:
                lines = ["Quest in progress (name not read)"]
                for n, _a, _w, state in sorted(prog["steps"]):
                    lines.append(f"Objective {n}: {labels[state]}")
            else:
                lines = [prog["name"]]
                for n, action, where, state in sorted(prog["steps"]):
                    lines.append(f"{action} {'any' if where == 'Any' else where}: {labels[state]}")
            if note:
                lines.append(note)
            text = "\n".join(lines)
        q = self.qcfg(giver)
        q["progress"] = text
        self.e.save_cfg()

    # ------------------------------------------------------------ PNJ
    def _dialog(self):
        """E devant le PNJ, puis clique tout le dialogue. False si pas de bouton E à l'écran."""
        for _ in range(2):
            self.e.wait(0.5)
            f = self.frame()
            if not self.e.vision.e_button_high(f):
                continue
            self.e.tap("interact", 0.1)
            self.e.wait(2)
            for _ in range(500):
                f = self.frame()
                H, W = f.shape[:2]
                pos = find(self.sub(f, W // 2 - 50, 2 * H // 3, 100, H // 3), _t("dialog"), 10, last=True)
                if pos is None:
                    break
                self.e.click_at(W // 2, 2 * H // 3 + pos[1] - 15)
                self.e.wait(0.15)
            self.e.mouse_move(350, self.oy(f) + 100)
            return True
        return False

    def talk(self, giver, again=False):
        """nm_gotoQuestgiver : reset, trajet gtq, E puis clics dans le dialogue. Avec again=True
        (quête rendue), on lui reparle tout de suite : la 1re fois il donne les récompenses,
        la 2e il donne la quête suivante."""
        name = GIVERS[giver][0]
        if self.menu_open:
            self.close_questlog()
        for _attempt in range(2):
            self.e.reset_character(convert=True)
            self.e.set_phase(f"Quest: going to {name}")
            self.e.run_script("gtq", GIVERS[giver][2])
            if self._dialog():
                self.e.log(f"Talked to {name}.")
                if again:
                    self.e.wait(1)
                    if self._dialog():
                        self.e.log(f"Talked to {name} again for the next quest.")
                return True
        self.e.log(f"[!] Couldn't reach {name} (no E prompt).")
        return False

    def take_new(self, giver):
        """Rien dans le journal après avoir rendu la quête : on retourne prendre la suivante."""
        name = GIVERS[giver][0]
        self.e.log(f"{name}: no new quest yet, going back to get it.")
        if not self.talk(giver):
            return None
        prog = self.read(giver)
        return None if prog == UNREADABLE else prog

    # ------------------------------------------------------------ décision
    def plan(self, giver, prog):
        """Que faire pour cette quête ? Renvoie ("field", champ), ("any", None), ("boost", id),
        ("wait", raison) ou ("done", None)."""
        bees = int(self.cfg.get("hive_bees", 50))
        todo = [s for s in prog["steps"] if s[3] == "todo"]
        if not todo:
            return ("done", None)
        for n, action, where, _ in todo:            # nourrir : rapide, à faire tout de suite
            if action == "Feed":
                key = f"{giver}|{prog.get('name')}|{where}"
                if time.time() - self._fed.get(key, 0) > 600:      # pas plus d'un essai / 10 min
                    self._fed[key] = time.time()
                    nums = self.bar_numbers(giver, n)
                    if nums is None:
                        self.e.log(f"Quest: couldn't read how many {where} to feed, not feeding "
                                   "(so nothing is wasted).")
                        continue
                    done, total = nums
                    if total - done > 0:
                        return ("feed", (where, total - done))
        giveup = self.cfg.setdefault("quest_giveup", {})
        for key in [k for k in giveup if k.startswith(giver + "|") and k.split("|")[1] != prog.get("name")]:
            giveup.pop(key)                         # quête suivante : on oublie les abandons
        for n, action, where, _ in todo:            # d'abord la récolte, dans l'ordre de Natro
            if action != "Collect":
                continue
            if giveup.get(f"{giver}|{prog.get('name')}|{n}", {}).get("skip_until", 0) > time.time():
                continue                            # trop long (pétales au hasard…) : abandonné un moment
            w = where.lower()
            if w == "any":
                return ("any", None)
            field = color_field(w, bees) or where
            return ("field", field)
        mob_last = self.cfg.setdefault("mob_last", {})
        for n, action, where, _ in todo:
            if action == "Kill" and where in MOBS:
                # comme Natro : le bug run s'en charge (QuestLadybugs, QuestSpider…)
                from .bugrun import QUEST_NAMES
                mob = QUEST_NAMES.get(where)
                if mob and mob not in self.e.quest_mobs:
                    self.e.quest_mobs.add(mob)
                    self.e.log(f"Quest: {where} added to the bug run.")
                continue
            elif action == "Get" and where in ("BlueBoost", "RedBoost"):
                bid = "blue" if where == "BlueBoost" else "red"
                if self.e.booster_ready(bid):
                    return ("boost", bid)
            elif action == "Get" and where == "Ant":
                self.e.quest_ant = True                  # machines.ant fera l'Ant Challenge
            elif action == "Get":
                what = "Ant Challenge" if where == "Ant" else where
                self.e.warn_once(f"q{action}{where}", f"Quest objective not supported yet: {what}.")
        return ("wait", "waiting for monsters to respawn / unsupported objectives")

    def check(self, giver):
        """Lit la quête, rend / prend une quête si besoin. Renvoie le plan (voir plan())."""
        name = GIVERS[giver][0]
        q = self.qcfg(giver)
        self.e.set_phase(f"Quest: checking {name}")
        prog = self.read(giver)
        if prog == UNREADABLE:
            # on ne sait pas : surtout pas aller voir le PNJ pour rien
            self.show(giver, None, "Couldn't read the quest log")
            return ("done", None)
        # pas de quête (en-tête absent après avoir tout fait défiler) → on va la prendre ;
        # quête finie (plus aucune barre à faire) → on va la rendre ; sinon on ne bouge pas
        # (une barre illisible, hors de l'écran par ex., compte comme « pas sûr » : on ne rend pas)
        finished = prog is None or (bool(prog["steps"]) and all(s[3] == "done" for s in prog["steps"]))
        if prog is None:
            self.e.log(f"{name}: no quest in the quest log, going to get one.")
        if finished:
            if giver == "black" and time.time() - q.get("last", 0) < BLACK_COOLDOWN:
                mins = int((BLACK_COOLDOWN - (time.time() - q.get("last", 0))) // 60) + 1
                self.show(giver, prog, f"Next quest in {mins} min")
                return ("done", None)
            if prog is not None:
                self.e.log(f"{name}: “{prog['name'] or 'quest'}” complete, handing it in.")
            handed_in = prog is not None
            if self.talk(giver, again=handed_in):
                if giver == "black":
                    q["last"] = time.time()
                if handed_in:
                    self.cfg["quests_done"] = int(self.cfg.get("quests_done", 0)) + 1
                    self.e.stats.quests += 1
                prog = self.read(giver)
                if prog == UNREADABLE:
                    prog = None
                if prog is None and handed_in and giver != "black":
                    prog = self.take_new(giver)
                if prog is not None:
                    self.e.log(f"{name}: new quest “{prog['name'] or '(name not read)'}”.")
        self.show(giver, prog)
        self.last_prog[giver] = prog
        if prog is None or prog["name"] is None:
            return ("done", None)            # nom inconnu : on ne sait pas quel champ faire
        return self.plan(giver, prog)

    def next_slot(self):
        """nm_QuestRotate : renvoie un réglage de champ pour la prochaine récolte, ou None."""
        givers = self.enabled()
        if not givers:
            return None
        if not self.e.vision.available():
            self.e.warn_once("questvision", "Quests need screen detection (Settings → Detection).")
            return None
        if not getattr(self.e.kb, "pointer", None):
            self.e.warn_once("questpointer", "Quests need the virtual pointer (run install.sh again).")
            return None
        field, watch, keys = None, None, []
        try:
            for giver in givers:
                kind, arg = self.check(giver)
                if kind == "feed":                 # comme Natro : nm_Feed(QuestFeed)
                    if self.menu_open:
                        self.close_questlog()
                    from .feed import feed
                    feed(self.e, arg[0], arg[1])    # juste ce qu'il manque à la quête
                    kind, arg = self.check(giver)
                if kind == "boost":
                    if self.menu_open:
                        self.close_questlog()
                    self.e.use_booster(arg)
                    kind, arg = self.check(giver)
                if kind == "field":
                    field = arg
                    watch = self._watch_steps(giver, field)
                    keys = [f"{giver}|{self.last_prog[giver]['name']}|{n}"
                            for n in (watch or {}).get("steps", [])]
                    break
                if kind == "any":
                    break                          # la récolte normale fait avancer la quête
        except RuntimeError as exc:
            self.e.log(f"[!] Quests skipped: {exc}")
        finally:
            if self.menu_open:
                try:
                    self.close_questlog()
                except RuntimeError:
                    self.menu_open = False
        if not field:
            return None
        slot = self._quest_slot(field)
        slot["return_type"] = self.cfg.get("quest_return", "Walk")
        slot["quest"] = True
        slot["quest_keys"] = keys
        if watch and self.cfg.get("quest_watch", True):
            slot["quest_watch"] = watch
        self.e.log(f"Quest: gathering in {field}.")
        return slot

    def _quest_slot(self, field):
        """Réglages de récolte pour une quête dans `field`. Comme Natro : on parcourt le champ,
        ce qui ramasse aussi les pétales des Blooms. Si le joueur a réglé ce champ dans Gather, on
        reprend ses réglages ; le motif « Stationary » (fait pour un arroseur, valeur par défaut de
        Natro pour Clover, Stump et Cactus) est remplacé par un motif qui bouge."""
        mine = next((s for s in self.cfg.get("field_slots", []) if s.get("field") == field), None)
        if mine:
            slot = dict(mine)                  # Natro : FieldUntilMins:=FieldUntilMins1 (durée du slot)
            slot["enabled"] = True
        else:
            slot = C.field_default_slot(self.cfg, field, True)          # FieldDefault (Natro + enregistrés)
            slot["gather_minutes"] = int(self.cfg.get("quest_gather_mins", 5))   # QuestGatherMins
        if slot.get("pattern") == "Stationary":
            # surtout pas un motif de coin (CornerXSnake…) : sans mur pour l'arrêter, il décale le
            # perso de ~9 tuiles à chaque passage. CenterSweep revient pile à son point de départ.
            slot.update(pattern="CenterSweep", size="M", width=1, sprinkler_loc="Center",
                        sprinkler_dist=1, rotate_dir="None", shiftlock=False, drift_comp=True)
        return slot

    # ------------------------------------------------------------ suivi pendant la récolte
    def _watch_steps(self, giver, field):
        """Les barres « Collect » de cette quête qui se font dans ce champ (à surveiller)."""
        prog = self.last_prog.get(giver)
        if not prog or not prog.get("name"):
            return None
        bees = int(self.cfg.get("hive_bees", 50))
        steps = []
        for n, action, where, state in prog["steps"]:
            if action == "Collect" and state == "todo":
                w = where.lower()
                if (color_field(w, bees) or where) == field:
                    steps.append(n)
        return {"giver": giver, "name": prog["name"], "steps": steps} if steps else None

    def _bar_states(self, f, head_y, ns):
        """État des barres n° `ns` de la quête sous l'en-tête (lecture de l'image seulement)."""
        H = f.shape[0]
        gap = find(self.sub(f, 0, head_y, 306, H - head_y), _t("questbargap"), 5)
        if gap is None:
            return None
        start = head_y + gap[1]
        out = {}
        for n in ns:
            y = BAR_SIZE * (n - 1) + start + BAR_GAP + 5
            if not 0 <= y < H:
                return None                    # barre hors de l'écran : on fera défiler
            out[n] = bar_state(f, y)
        return out

    def bar_numbers(self, giver, n):
        """(fait, total) lus sur la barre n° n de la quête (« Feed 30 Blueberries. 12/30 »),
        ou None. Le journal doit être ouvert sur la quête (pendant check())."""
        from PIL import Image
        from . import report
        if not report.ocr_available():
            return None
        f = self.frame()
        hy = self._find_header(f, giver)
        if hy is None:
            return None
        H = f.shape[0]
        gap = find(self.sub(f, 0, hy, 306, H - hy), _t("questbargap"), 5)
        if gap is None:
            return None
        y0 = hy + gap[1] + BAR_SIZE * (n - 1) + BAR_GAP
        crop = self.sub(f, BAR_INSET, y0, 290, BAR_SIZE - BAR_GAP)
        txt = report.ocr_text(Image.fromarray(crop.clip(0, 255).astype("uint8")), 6)
        num = r"(\d[\d,. ]*\d|\d)"
        m = re.search(num + r"\s*/\s*" + num, txt)
        if m:
            done, total = (int(re.sub(r"\D", "", g)) for g in m.groups())
        else:
            m = re.search(r"(?:feed|give)\s+" + num, txt, re.I)
            if not m:
                self.e.dlog(f"Quest bar {n} unreadable: {txt!r}")
                return None
            done, total = 0, int(re.sub(r"\D", "", m[1]))
        self.e.dlog(f"Quest bar {n}: {done}/{total} ({txt.strip()!r})")
        return done, total

    def note_time(self, slot, seconds, done):
        """Temps passé dans le champ pour ces barres. Au-delà du réglage « Give up after », on laisse
        tomber ce champ 2 h (objets qui apparaissent au hasard, comme les pétales) : la macro
        reprend ses champs normaux, et la quête avance quand même si elle peut."""
        limit = float(self.cfg.get("quest_giveup_min", 30)) * 60
        giveup = self.cfg.setdefault("quest_giveup", {})
        for key in slot.get("quest_keys", []):
            if done:
                giveup.pop(key, None)
                continue
            g = giveup.setdefault(key, {"spent": 0, "skip_until": 0})
            g["spent"] = g.get("spent", 0) + seconds
            if limit and g["spent"] >= limit:
                g["spent"] = 0
                g["skip_until"] = time.time() + 2 * 3600
                giver, name, _n = key.split("|")
                msg = (f"Quest “{name}”: {slot['field']} is taking more than "
                       f"{int(limit // 60)} min, giving up on it for 2 h (back to your fields).")
                self.e.log(msg)
                try:
                    self.e.wh_status(msg)
                except Exception:  # noqa: BLE001
                    pass

    def watch_start(self, slot):
        """Ouvre le journal sur la quête et le laisse ouvert pendant la récolte."""
        w = slot.get("quest_watch")
        if not w:
            return
        try:
            self.read(w["giver"])
            self.e.log(f"Quest: quest log left open, back to the hive as soon as "
                       f"“{w['name']}” is done here.")
        except RuntimeError:
            pass

    def watch_done(self, slot, scroll=False):
        """Vrai si les barres de ce champ sont toutes « Complete ». Sans `scroll`, on ne fait que
        regarder l'image (rien ne bouge : possible en plein motif) ; avec, on rouvre / refait
        défiler le journal si besoin (entre deux passages du motif)."""
        w = slot.get("quest_watch")
        if not w:
            return False
        try:
            f = self.frame()
            hy = self._find_header(f, w["giver"])
            states = self._bar_states(f, hy, w["steps"]) if hy is not None else None
            if states is None:
                if not scroll:
                    return False
                prog = self.read(w["giver"])
                if prog in (None, UNREADABLE) or prog.get("name") != w["name"]:
                    return prog is None        # plus de quête dans le journal : rien à faire ici
                states = {n: st for n, _a, _w, st in prog["steps"]}
        except RuntimeError:
            return False
        return all(states.get(n) == "done" for n in w["steps"])

    def watch_stop(self):
        if self.menu_open:
            try:
                self.close_questlog()
            except RuntimeError:
                self.menu_open = False
