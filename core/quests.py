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

import numpy as np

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
        # --- chaîne principale vers le Mythic Egg (Black Bear 56-75) : ajout Natrux,
        # absent de Natro (qui ne gère que les répétables ci-dessus). Barres dans
        # l'ordre du journal ; « Ant » = champ des fourmis (non géré, voir plan()).
        "Bamboo Boogie 2: Bamboo Boogaloo": [(1, "Collect", "Bamboo")],
        "Rocky Red Mountain": [(1, "Collect", "Red"), (2, "Collect", "Mountain Top"), (3, "Collect", "Dandelion")],
        "Can't Without Ants": [(1, "Collect", "Any"), (2, "Collect", "Ant")],
        "The 15 Bee Zone": [(1, "Collect", "Cactus"), (2, "Collect", "Pumpkin"), (3, "Collect", "Pine Tree"), (4, "Collect", "Rose")],
        "Bubble Trouble": [(1, "Collect", "Blue"), (2, "Collect", "Stump"), (3, "Collect", "Blue Flower")],
        "Sweet And Sour": [(1, "Collect", "Pineapple"), (2, "Collect", "Mushroom")],
        "Rare Red Clover": [(1, "Collect", "Red"), (2, "Collect", "Clover")],
        "Low Tier Treck": [(1, "Collect", "Strawberry"), (2, "Collect", "Spider"), (3, "Collect", "Bamboo"), (4, "Collect", "Clover"),
                           (5, "Collect", "Blue Flower"), (6, "Collect", "Mushroom"), (7, "Collect", "Dandelion"), (8, "Collect", "Sunflower")],
        "Okey-Pokey": [(1, "Collect", "White"), (2, "Collect", "Rose"), (3, "Collect", "Cactus")],
        "Pollen Fetcher 6": [(1, "Collect", "Any")],
        "Capsaicin Collector": [(1, "Collect", "Red"), (2, "Collect", "Pepper"), (3, "Collect", "Spider"), (4, "Collect", "Dandelion")],
        "Mountain Mix": [(1, "Collect", "Red"), (2, "Collect", "Blue"), (3, "Collect", "Mountain Top")],
        "You Blue It": [(1, "Collect", "Blue"), (2, "Collect", "Blue Flower"), (3, "Collect", "Ant")],
        "Variety Fetcher 2": [(1, "Collect", "Pepper"), (2, "Collect", "Pineapple"), (3, "Collect", "Strawberry"), (4, "Collect", "Pine Tree")],
        "Getting Stumped": [(1, "Collect", "Any"), (2, "Collect", "Stump")],
        "Weed Wacker 3": [(1, "Collect", "Pepper"), (2, "Collect", "Bamboo"), (3, "Collect", "Clover")],
        "All-Whitey Then": [(1, "Collect", "White"), (2, "Collect", "Spider"), (3, "Collect", "Dandelion"), (4, "Collect", "Cactus")],
        "Red Delicacy": [(1, "Collect", "Red"), (2, "Collect", "Strawberry"), (3, "Collect", "Pumpkin"), (4, "Collect", "Coconut")],
        "Boss Battles": [(1, "Collect", "Coconut"), (2, "Collect", "Stump"), (3, "Collect", "Ant")],
        "Myth In The Making": [(1, "Collect", "Red"), (2, "Collect", "Blue"), (3, "Collect", "Sunflower"), (4, "Collect", "Dandelion"),
                               (5, "Collect", "Mushroom"), (6, "Collect", "Blue Flower"), (7, "Collect", "Clover"), (8, "Collect", "Strawberry"),
                               (9, "Collect", "Spider"), (10, "Collect", "Bamboo"), (11, "Collect", "Pineapple"), (12, "Collect", "Stump"),
                               (13, "Collect", "Cactus"), (14, "Collect", "Pumpkin"), (15, "Collect", "Pine Tree"), (16, "Collect", "Rose"),
                               (17, "Collect", "Mountain Top"), (18, "Collect", "Pepper"), (19, "Collect", "Coconut")],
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

# Black Bear : répétables de Natro (18 premières entrées) vs chaîne principale
# Mythic Egg (ajout Natrux, absente de Natro) — mode choisi dans l'UI (quests.black.mode)
BLACK_REPEATABLE = None   # rempli après QUESTS ci-dessous
BLACK_CHAIN = None


def _black_sets():
    global BLACK_REPEATABLE, BLACK_CHAIN
    if BLACK_REPEATABLE is None:
        names = list(QUESTS["black"])
        BLACK_REPEATABLE, BLACK_CHAIN = names[:18], names[18:]
    return BLACK_REPEATABLE, BLACK_CHAIN


GIVERS = {
    # id : (nom affiché, images de l'en-tête dans le journal, trajet gtq)
    "polar": ("Polar Bear", ["polar_bear", "polar_bear2", "polar_bear3"], "polar"),
    "black": ("Black Bear", ["black_bear"] + [f"black_bear{i}" for i in range(2, 7)], "black"),
    "bucko": ("Bucko Bee", ["bucko", "bucko2"], "bucko"),
    "riley": ("Riley Bee", ["riley", "riley2"], "riley"),
    "brown": ("Brown Bear", [f"brown_bear{i}" for i in range(1, 6)], "brown"),
}
ORDER = ["polar", "black", "bucko", "riley", "brown"]  # nm_QuestRotate : Brown en dernier si rien d'autre

BLACK_COOLDOWN = 3600                                  # Natro : 1 h entre deux quêtes du Black Bear

# Barres d'objectifs (Natro : QuestBarGapSize, QuestBarSize, QuestBarInset)
BAR_GAP, BAR_SIZE, BAR_INSET = 10, 50, 16
INCOMPLETE = [0xF46C55, 0x6EFF60]
COMPLETE = [0x87D58B]                                 # barre verte « Complete! »
NEUTRAL = [0x96C3DE, 0xE5F0F7, 0x1B2A35]               # bordure, barre de titre, texte
COLOR_TOL = 12


def parse_brown_line(text):
    """Objectif Brown Bear lu en OCR -> (action, cible) ou None.

    Les quêtes Brown sont générées (champs/couleurs aléatoires, montants
    variables) : comme nm_BrownQuestProg de Natro, on lit les barres une à
    une plutôt que de chercher un nom de quête dans une table."""
    t = " ".join(str(text).split())
    # pas d'ancre « Collect » : l'OCR le lit souvent de travers (« pllect »…) ;
    # le montant + « Pollen from the … » suffit à identifier l'objectif
    m = re.search(r"[\d,]+ (?:(?:Red|Blue|White) )?Pollen from the (.+?)(?: Field|\.| Fie)", t)
    if m:
        name = m.group(1).strip()
        for suffix in (" Patch", " Forest"):
            if name.endswith(suffix):
                name = name[: -len(suffix)]
        return ("Collect", name)
    m = re.search(r"[\d,]+ (Red|Blue|White) Pollen", t)
    if m:
        return ("Collect", m.group(1).capitalize())
    if re.search(r"[\d,]+ Pollen", t):
        return ("Collect", "Any")
    return None


def color_field(color, bees):
    """Champ choisi par Natro pour une couleur de pollen, selon le nombre d'abeilles."""
    if color == "red":
        return "Pepper" if bees >= 35 else "Rose" if bees >= 15 else "Strawberry" if bees >= 5 else "Mushroom"
    if color == "blue":
        return "Pine Tree" if bees >= 15 else "Bamboo" if bees >= 5 else "Blue Flower"
    if color == "white":
        return "Pineapple" if bees >= 10 else "Spider" if bees >= 5 else "Sunflower"
    return None


def _near(rgb, colors):
    for c in colors:
        if all(abs(int(rgb[i]) - ((c >> (16 - 8 * i)) & 255)) <= COLOR_TOL for i in range(3)):
            return True
    return False


def _tint(title):
    """Teinte de la scène (nuit) : couleur observée de la barre de titre / couleur de Natro (0xE5F0F7),
    par canal. (1, 1, 1) de jour ou si la mesure n'est pas plausible."""
    if title is None:
        return (1.0, 1.0, 1.0)
    ref = ((0xE5F0F7 >> 16) & 255, (0xE5F0F7 >> 8) & 255, 0xE5F0F7 & 255)
    ratio = tuple(float(c) / r for c, r in zip(title, ref))
    return ratio if all(0.3 <= x <= 1.1 for x in ratio) else (1.0, 1.0, 1.0)


def _is(rgb, color, tint):
    exp = (((color >> 16) & 255) * tint[0], ((color >> 8) & 255) * tint[1], (color & 255) * tint[2])
    return all(abs(a - b) <= COLOR_TOL for a, b in zip(rgb[:3], exp))


def _bar_state_rgb(rgb, title=None):
    """nm_*QuestProg de Natro : barre « à faire » = rouge 0xF46C55 ou vert 0x6EFF60 ; bordure, titre ou
    texte = inconnu ; toute autre couleur = « Complete! » (les verts pâles varient d'un PNJ à l'autre).
    Ce sont exactement les couleurs vues sous Sober de jour ; `title` : couleur de la barre de titre
    sur la même image, qui donne la teinte de nuit (les couleurs de Natro sont alors multipliées par elle)."""
    rgb = tuple(int(v) for v in rgb[:3])
    tint = _tint(title)
    if any(_is(rgb, c, tint) for c in INCOMPLETE):
        return "todo"
    if any(_is(rgb, c, tint) for c in NEUTRAL):
        return "unknown"
    return "done"


def _title_color(f, start):
    """Couleur de la barre de titre au-dessus de la première barre (à gauche, loin du texte), ou None."""
    y0 = int(start) - 22
    if y0 < 0 or y0 + 12 > f.shape[0]:
        return None
    seg = f[y0:y0 + 12, 20:60, :3].reshape(-1, 3)
    return tuple(int(v) for v in np.median(seg, axis=0))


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
    def _has_cooldown(self, giver):
        """Black Bear et Brown Bear : 1 h entre deux quêtes (Natro : LastBlackQuest). La chaîne
        principale (Mainline) du Black Bear n'a pas d'attente : la quête suivante est donnée aussitôt."""
        if giver == "black":
            return self.qcfg("black").get("mode") != "Mainline"
        return giver == "brown"

    def qcfg(self, giver):
        q = self.cfg.setdefault("quests", {})
        return q.setdefault(giver, {"enabled": False, "progress": "", "last": 0, "mode": "Repeatable"})

    def _quest_names(self, giver):
        """Noms de quêtes candidats pour la lecture du titre, selon le mode Black Bear."""
        if giver != "black":
            return list(QUESTS[giver])
        rep, chain = _black_sets()
        return list(chain if self.qcfg("black").get("mode") == "Mainline" else rep)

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
        return find(self.sub(f, 0, self.oy(f) + 72, 350, 80), _t("questlog"), 2) is not None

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
        names = list(GIVERS[giver][1])
        if giver == "black" and self.qcfg("black").get("mode") == "Mainline":
            # pas de préfixe « Black Bear: » dans la chaîne principale : le
            # titre de la quête sert d'en-tête (images Sober si présentes, sinon OCR)
            names = [n.lower() for n in self._quest_names("black")] + names
        for name in names:
            try:
                pos = find(area, _t(name), 50)
            except OSError:
                continue    # image d'en-tête absente : l'OCR prend le relais
            if pos:
                return pos[1] + top
        return None

    def _gap_offset(self, f, head_y):
        """Décalage du premier interstice (barre bleue) sous l'en-tête, ou None.
        Image de Natro d'abord ; repli par contraste quand la teinte de nuit
        change les couleurs de l'interface."""
        H = f.shape[0]
        if head_y is None or not 0 <= head_y < H - 10:
            return None
        pos = find(self.sub(f, 0, head_y, 306, H - head_y), _t("questbargap"), 5)
        if pos is not None:
            return pos[1]
        top = max(int(head_y) - 6, 0)
        bg_rows = f[top:max(int(head_y) - 3, top + 1), 20:280, :3]
        if bg_rows.size == 0:
            return None
        bg = np.median(bg_rows.reshape(-1, 3), axis=0)
        for y in range(int(head_y) + 16, min(int(head_y) + 42, H)):
            row = f[y, 20:280, :3]
            if row.size == 0:
                continue
            if float(np.abs(np.median(row, axis=0) - bg).mean()) > 22:
                return y - int(head_y)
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
        # l'en-tête est une ligne « Black Bear » SEULE : les lignes de dialogue /
        # d'objectifs mentionnant le PNJ (« Complete! Talk to Black Bear. ») ne
        # doivent pas passer pour l'en-tête (elles décalent titre et barres)
        want = " ".join(GIVERS[giver][0].lower().split())
        # Black Bear mainline: le journal affiche seulement le nom de la quête
        # (« Can't Without Ants »), sans préfixe « Black Bear: ».
        mainline = set()
        if giver == "black" and self.qcfg("black").get("mode") == "Mainline":
            mainline = {re.sub(r"[^a-z0-9 ]", "", n.lower()).strip()
                        for n in self._quest_names("black")}
        lines = {}
        for w, x, y, ww, hh in words:
            key = int(round(y / 8))
            lines.setdefault(key, []).append((x, w, y))
        for key in sorted(lines):
            row = sorted(lines[key])
            text = " ".join(w for _, w, _ in row).lower().strip(":., ")
            norm = re.sub(r"[^a-z0-9 ]", "", text).strip()
            # la ligne d'en-tête commence par le nom du PNJ ; les lignes de
            # dialogue (« Complete! Talk to Black Bear. ») commencent ailleurs
            if (text == want or text.startswith(want + " ") or text.startswith(want + ":")
                    or norm in mainline):
                y = row[0][2]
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
            if y is None and (i == 1 or i % 3 == 0):   # lecture du texte : un peu lente, pas à chaque cran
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
        self._title_text = txt
        names = self._quest_names(giver)
        low = {n.lower(): n for n in names}
        hit = difflib.get_close_matches(txt.lower(), list(low), n=1, cutoff=0.6)
        if not hit:      # le titre peut être collé à d'autres mots : on cherche chaque nom dedans
            hit = [k for k in low if k in txt.lower()][:1]
        self.e.dlog(f"Quest title read: {txt!r} → {low[hit[0]] if hit else 'no match'}")
        return low[hit[0]] if hit else None

    # ------------------------------------------------------------ lecture d'une quête
    def _bar_state(self, f, start, n):
        """État de la barre d'objectif n (couleur du pixel de la barre, comme Natro)."""
        H = f.shape[0]
        y = start + BAR_GAP + 5 + BAR_SIZE * (n - 1)
        if not 0 <= y < H:
            return "unknown"
        return _bar_state_rgb(f[y, BAR_INSET + 10, :3], _title_color(f, start))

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
        gap = self._gap_offset(f, head_y)
        if gap is None:
            self.e.warn_once("qgap" + giver, f"{GIVERS[giver][0]}: quest bars not found in the quest log.")
            self.e.debug_shot(f"quest_{giver}")
            return UNREADABLE
        start = head_y + gap
        if giver == "brown":
            return self._read_brown(f, start)
        title_area = self.sub(f, 0, start - 30, 306, 30)
        quest = None
        for n in self._quest_names(giver):
            try:
                if find(title_area, _t(n.lower()), 10):
                    quest = n
                    break
            except OSError:
                continue    # pas d'image de titre pour cette quête (chaîne Mythic Egg) : OCR ci-dessous
        if quest is None:
            quest = self.ocr_title(f, start, giver)
        if quest is None and "talk to" in getattr(self, "_title_text", "").lower():
            # le texte lu dit de parler au PNJ : quête terminée, on va la rendre
            # (plutôt que de rester bloqué sur un titre non reconnu)
            return {"name": "Complete", "steps": [(1, "Collect", "Any", "done")]}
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
                if _near(rgb, INCOMPLETE):
                    state = "todo"
                elif _near(rgb, COMPLETE):
                    state = "done"
                else:
                    break                      # plus une barre : l'en-tête de la quête suivante
                out.append((n, "Objective", str(n), state))
                y += BAR_SIZE
            return {"name": None, "steps": out}
        steps = QUESTS[giver][quest]
        # toute la quête doit être visible (sinon on descend un peu)
        for _ in range(5):
            found = 0
            for k in range(len(steps)):
                if self._bar_state(f, start, k + 1) == "unknown":
                    break
                found += 1
            if found >= len(steps):
                break
            oy = self.oy(f)
            self.e.scroll_at(30, oy + 225, -1)
            self.e.mouse_move(350, oy + 100)
            self.e.wait(0.5)
            f = self.frame()
            hy = self._find_header(f, giver)
            if hy is None:
                hy = self._find_header_ocr(f, giver)
            g2 = self._gap_offset(f, hy) if hy is not None else None
            start = hy + g2 if hy is not None and g2 is not None else start - 150
        out = []
        for n, action, where in steps:
            out.append((n, action, where, self._bar_state(f, start, n)))
        return {"name": quest, "steps": out}

    def _read_brown(self, f, start):
        """nm_BrownQuestProg : pas de nom fixe, on lit chaque objectif en OCR."""
        from PIL import Image
        from . import report
        if not report.ocr_available():
            self.e.warn_once("qbrownocr", "Brown Bear: install tesseract so Natrux can read its objectives.")
            return UNREADABLE
        H = f.shape[0]
        # limiter à la section Brown : la barre de titre blanche suivante
        # (quest suivante) termine la section — sans ça, l'OCR embarque les
        # objectifs des quêtes en dessous (Polar, Panda…) comme objectifs Brown
        end = H
        panel = f[:, :306]
        bright_row = (panel.min(axis=2) > 200).mean(axis=1)
        for yy in range(start + BAR_SIZE, H):
            if bright_row[yy] > 0.85:
                end = yy
                break
        area = self.sub(f, 0, start, 306, end - start)
        words = report.ocr_words(Image.fromarray(area.clip(0, 255).astype("uint8")))
        lines, cur, cury = [], [], None
        for w, x, y, ww, hh in sorted(words, key=lambda t: (t[2], t[1])):
            if cury is None or abs(y - cury) <= 6:
                cur.append((x, w))
                cury = y if cury is None else cury
            else:
                lines.append(" ".join(t for _, t in sorted(cur)))
                cur, cury = [(x, w)], y
        if cur:
            lines.append(" ".join(t for _, t in sorted(cur)))
        merged = []
        for ln in (" ".join(s.split()) for s in lines):
            if merged and not merged[-1].rstrip().endswith((".", "!")):
                merged[-1] += " " + ln        # objectif coupé en deux lignes
            elif ln:
                merged.append(ln)
        steps, n = [], 0
        for ln in merged:
            parsed = parse_brown_line(ln)
            if not parsed:
                continue
            n += 1
            state = "done" if "Complete!" in ln else "todo"
            bar = self._bar_state(f, start, n)
            if bar in ("todo", "done"):
                state = bar
            steps.append((n, parsed[0], parsed[1], state))
        self.e.dlog(f"Brown Bear objectives read: {steps}")
        return {"name": "Brown Bear", "steps": steps}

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
                    # le template Windows du dialogue rate souvent sous Sober :
                    # clics d'avancement fixes en bas au centre tant que le
                    # prompt E du PNJ n'est pas revenu (dialogue terminé)
                    if self.e.vision.e_button_high(f):
                        break
                    self.e.click_at(W // 2, H - 110)
                    self.e.wait(0.4)
                    continue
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
        # Comme nm_*QuestProg : mémoriser tous les objectifs en parallèle, même
        # si la première barre de pollen va nous envoyer dans un champ.
        from .bugrun import QUEST_NAMES
        for _, action, where, _ in todo:
            if action == "Kill":
                mob = QUEST_NAMES.get("Ladybugs" if where == "All" else where)
                if mob and mob not in self.e.quest_mobs:
                    self.e.quest_mobs.add(mob)
                    self.e.log(f"Quest: {where} added to the bug run.")
            elif action == "Get" and where == "Ant":
                self.e.quest_ant = True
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
        any_seen = False
        for n, action, where, _ in todo:            # d'abord la récolte, dans l'ordre de Natro
            if action != "Collect":
                continue
            if giveup.get(f"{giver}|{prog.get('name')}|{n}", {}).get("skip_until", 0) > time.time():
                continue                            # trop long (pétales au hasard…) : abandonné un moment
            if where == "Ant":
                self.e.warn_once("qant", "Quest objective not supported yet: Ant Field pollen.")
                continue
            w = where.lower()
            if w == "any":
                # Natro : « any » met QuestGatherField à "None" SANS arrêter la
                # recherche — un objectif concret plus loin (ou le PNJ suivant)
                # peut encore donner un champ. On continue donc.
                any_seen = True
                continue
            field = color_field(w, bees) or where
            return ("field", field)
        if any_seen:
            return ("any", None)
        for n, action, where, _ in todo:
            if action == "Get" and where in ("BlueBoost", "RedBoost"):
                bid = "blue" if where == "BlueBoost" else "red"
                if self.e.booster_ready(bid):
                    return ("boost", bid)
            elif action == "Get" and where != "Ant":
                self.e.warn_once(f"q{action}{where}", f"Quest objective not supported yet: {where}.")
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
            if self._has_cooldown(giver) and time.time() - q.get("last", 0) < BLACK_COOLDOWN:
                mins = int((BLACK_COOLDOWN - (time.time() - q.get("last", 0))) // 60) + 1
                self.show(giver, prog, f"Next quest in {mins} min")
                return ("done", None)
            if prog is not None:
                self.e.log(f"{name}: “{prog['name'] or 'quest'}” complete, handing it in.")
            handed_in = prog is not None
            if self.talk(giver, again=handed_in):
                if giver in ("black", "brown"):
                    q["last"] = time.time()
                if handed_in:
                    self.cfg["quests_done"] = int(self.cfg.get("quests_done", 0)) + 1
                    self.e.stats.quests += 1
                prog = self.read(giver)
                if prog == UNREADABLE:
                    prog = None
                if prog is None and handed_in and giver not in ("black", "brown"):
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
                    continue                       # Natro : QuestGatherField reste "None" → PNJ suivant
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
        slot["gather_minutes"] = int(self.cfg.get("quest_gather_mins", 5))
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
            slot = dict(mine)
            slot["enabled"] = True
        else:
            slot = C.field_slot_from_defaults(field, True)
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
        gap = self._gap_offset(f, head_y)
        if gap is None:
            return None
        start = head_y + gap
        out = {}
        for n in ns:
            y = BAR_SIZE * (n - 1) + start + BAR_GAP + 5
            if not 0 <= y < H:
                return None                    # barre hors de l'écran : on fera défiler
            out[n] = _bar_state_rgb(f[y, BAR_INSET + 10, :3], _title_color(f, start))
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
            hy = self._find_header_ocr(f, giver)
        if hy is None:
            return None
        gap = self._gap_offset(f, hy)
        if gap is None:
            return None
        y0 = hy + gap + BAR_SIZE * (n - 1) + BAR_GAP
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
                    return False             # en-tête absent ≠ barres terminées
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
