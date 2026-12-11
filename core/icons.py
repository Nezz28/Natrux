"""Icônes des 17 champs, dessinées par le programme (pas d'images du jeu).

Chaque icône : un petit dessin du champ, avec une bordure de la couleur de son pollen
(blanc, bleu ou rouge), comme dans Bee Swarm Simulator.
"""
import math
import os

from PIL import Image, ImageDraw

POLLEN = {  # couleur du pollen de chaque champ
    "Sunflower": "white", "Dandelion": "white", "Mushroom": "red", "Blue Flower": "blue",
    "Clover": "white", "Spider": "white", "Strawberry": "red", "Bamboo": "blue",
    "Pineapple": "white", "Stump": "blue", "Cactus": "white", "Pumpkin": "white",
    "Pine Tree": "blue", "Rose": "red", "Mountain Top": "white", "Coconut": "white",
    "Pepper": "red",
}
RING = {"white": (235, 235, 240), "blue": (70, 140, 255), "red": (240, 70, 70)}
BG = (32, 32, 39)

S = 128      # dessin en 128 px, réduit ensuite (bords lisses)


def _petals(d, cx, cy, n, r_out, r_in, color, outline=None):
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = cx + math.cos(a) * r_out * 0.62, cy + math.sin(a) * r_out * 0.62
        d.ellipse([x - r_in, y - r_in, x + r_in, y + r_in], fill=color, outline=outline)


def _draw(d, field):
    c = S / 2
    if field == "Sunflower":
        _petals(d, c, c, 12, 52, 15, (255, 205, 40))
        d.ellipse([c - 20, c - 20, c + 20, c + 20], fill=(110, 70, 30))
    elif field == "Dandelion":
        d.line([c, c + 10, c, S - 18], fill=(90, 170, 70), width=6)
        for i in range(16):
            a = 2 * math.pi * i / 16
            d.line([c, c - 8, c + math.cos(a) * 30, c - 8 + math.sin(a) * 30], fill=(250, 250, 250), width=3)
        d.ellipse([c - 7, c - 15, c + 7, c - 1], fill=(240, 220, 120))
    elif field == "Mushroom":
        d.rectangle([c - 12, c, c + 12, S - 22], fill=(240, 230, 210))
        d.pieslice([c - 42, c - 38, c + 42, c + 26], 180, 360, fill=(220, 45, 45))
        for x, y, r in ((-20, -18, 7), (8, -24, 6), (24, -6, 5), (-4, -6, 5)):
            d.ellipse([c + x - r, c + y - r, c + x + r, c + y + r], fill=(255, 255, 255))
    elif field == "Blue Flower":
        _petals(d, c, c, 6, 54, 19, (80, 140, 255))
        d.ellipse([c - 13, c - 13, c + 13, c + 13], fill=(255, 225, 90))
    elif field == "Clover":
        for dx, dy in ((0, -17), (-16, 8), (16, 8)):
            d.ellipse([c + dx - 18, c + dy - 18, c + dx + 18, c + dy + 18], fill=(70, 180, 80))
        d.line([c, c + 8, c + 6, S - 18], fill=(50, 140, 60), width=6)
    elif field == "Spider":
        for i in range(8):
            a = 2 * math.pi * i / 8
            d.line([c, c, c + math.cos(a) * 46, c + math.sin(a) * 46], fill=(200, 200, 210), width=2)
        for r in (14, 28, 42):
            pts = [(c + math.cos(2 * math.pi * i / 8) * r, c + math.sin(2 * math.pi * i / 8) * r) for i in range(9)]
            d.line(pts, fill=(200, 200, 210), width=2)
        d.ellipse([c - 9, c - 9, c + 9, c + 9], fill=(40, 40, 45))
    elif field == "Strawberry":
        d.polygon([(c - 34, c - 14), (c + 34, c - 14), (c, c + 42)], fill=(230, 50, 60))
        d.ellipse([c - 34, c - 34, c + 34, c + 6], fill=(230, 50, 60))
        for x, y in ((-14, -10), (8, -14), (-4, 6), (14, 2), (0, 22), (-20, -24), (20, -22)):
            d.ellipse([c + x - 2, c + y - 3, c + x + 2, c + y + 3], fill=(255, 230, 120))
        d.polygon([(c - 20, c - 34), (c, c - 22), (c + 20, c - 34), (c, c - 44)], fill=(70, 170, 70))
    elif field == "Bamboo":
        for x in (-24, 0, 24):
            d.rectangle([c + x - 7, 18, c + x + 7, S - 18], fill=(110, 190, 90))
            for y in (40, 66, 92):
                d.line([c + x - 7, y, c + x + 7, y], fill=(60, 120, 50), width=3)
    elif field == "Pineapple":
        d.ellipse([c - 26, c - 14, c + 26, c + 46], fill=(235, 175, 40))
        for x, y in ((-12, 0), (6, 0), (-3, 14), (15, 14), (-16, 16), (-8, 28), (10, 28), (0, 40)):
            d.polygon([(c + x, c + y - 5), (c + x + 5, c + y), (c + x, c + y + 5), (c + x - 5, c + y)],
                      fill=(185, 120, 25))
        for dx in (-14, 0, 14):
            d.polygon([(c + dx - 7, c - 12), (c + dx, c - 48), (c + dx + 7, c - 12)], fill=(70, 160, 70))
    elif field == "Stump":
        d.rectangle([c - 34, c - 6, c + 34, c + 34], fill=(140, 95, 55))
        d.ellipse([c - 34, c - 24, c + 34, c + 10], fill=(200, 160, 110))
        for r in (8, 18, 28):
            d.ellipse([c - r, c - 7 - r / 2, c + r, c - 7 + r / 2], outline=(150, 105, 60), width=2)
    elif field == "Cactus":
        d.rounded_rectangle([c - 12, 22, c + 12, S - 18], radius=12, fill=(70, 170, 90))
        d.rounded_rectangle([c - 40, 46, c - 22, 82], radius=9, fill=(70, 170, 90))
        d.rectangle([c - 30, 72, c - 10, 84], fill=(70, 170, 90))
        d.rounded_rectangle([c + 22, 38, c + 40, 72], radius=9, fill=(70, 170, 90))
        d.rectangle([c + 10, 62, c + 30, 74], fill=(70, 170, 90))
    elif field == "Pumpkin":
        for dx in (-22, 22, 0):
            d.ellipse([c + dx - 26, c - 24, c + dx + 26, c + 34], fill=(240, 140, 40), outline=(200, 100, 25), width=2)
        d.rectangle([c - 5, c - 36, c + 5, c - 20], fill=(90, 130, 50))
    elif field == "Pine Tree":
        for i, w in enumerate((44, 34, 24)):
            y = 92 - i * 26
            d.polygon([(c - w, y), (c + w, y), (c, y - 40)], fill=(40, 140, 80))
        d.rectangle([c - 7, 92, c + 7, S - 16], fill=(120, 80, 45))
    elif field == "Rose":
        d.line([c, c + 10, c, S - 16], fill=(60, 150, 70), width=6)
        d.ellipse([c - 30, c - 34, c + 30, c + 20], fill=(215, 40, 60))
        d.arc([c - 18, c - 24, c + 18, c + 8], 200, 520, fill=(150, 20, 40), width=4)
        d.arc([c - 8, c - 16, c + 8, c], 0, 300, fill=(150, 20, 40), width=3)
    elif field == "Mountain Top":
        d.polygon([(14, S - 22), (c - 6, 26), (S - 14, S - 22)], fill=(130, 130, 145))
        d.polygon([(c - 22, 54), (c - 6, 26), (c + 12, 54), (c, 48), (c - 10, 56)], fill=(245, 245, 250))
    elif field == "Coconut":
        d.ellipse([c - 36, c - 32, c + 36, c + 40], fill=(120, 80, 45))
        d.ellipse([c - 30, c - 26, c + 30, c + 6], fill=(150, 105, 60))
        for dx in (-12, 0, 12):
            d.ellipse([c + dx - 4, c - 14, c + dx + 4, c - 6], fill=(60, 40, 25))
    elif field == "Pepper":
        d.polygon([(c - 6, c - 26), (c + 22, c - 26), (c + 24, c - 4), (c + 12, c + 20), (c - 10, c + 38),
                   (c - 34, c + 46), (c - 20, c + 28), (c - 8, c + 4)], fill=(220, 40, 40))
        d.line([(c + 8, c - 26), (c + 8, c - 40), (c + 18, c - 46)], fill=(70, 150, 60), width=6)

_CACHE = {}

# Tes propres images (facultatif) : assets/fields/<champ>.png, ex. « Pine Tree.png » ou
# « pine_tree.png ». Ce dossier n'est pas publié sur GitHub (.gitignore).
CUSTOM_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fields")


def _custom(field):
    if not os.path.isdir(CUSTOM_DIR):
        return None
    want = {field.lower(), field.lower().replace(" ", "_"), field.lower().replace(" ", "-"),
            field.lower().replace(" ", "")}
    for name in os.listdir(CUSTOM_DIR):
        stem, ext = os.path.splitext(name)
        if stem.lower() in want and ext.lower() in (".png", ".jpg", ".jpeg", ".webp"):
            try:
                img = Image.open(os.path.join(CUSTOM_DIR, name)).convert("RGBA")
            except OSError:
                return None
            side = max(img.size)                      # centrée dans un carré, sans déformer
            square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            square.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
            return square
    return None


from .drawn_icons import DRAWN  # noqa: E402

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
UI_FONTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui", "fonts")
GAME_DIR = os.path.join(ASSETS, "game")
_GAME_CACHE = {}

# Images du jeu que tu as téléchargées (decals Roblox, nommées « … [numéro].png ») : Natrux les
# reconnaît à leur numéro, où que tu les aies rangées dans assets/. Seuls les numéros sont dans
# le code ; les images restent sur ton PC.
ASSET_IDS = {
    # champs
    "Bamboo": 3751022507, "Blue Flower": 3751023154, "Cactus": 3751023295, "Clover": 3751023400,
    "Coconut": 3751023560, "Dandelion": 3751023703, "Mushroom": 3751023843, "Pepper": 3751023951,
    "Pineapple": 3751024066, "Pine Tree": 3751024183, "Pumpkin": 3751024316, "Rose": 3751024507,
    "Spider": 3751024636, "Strawberry": 3751024763, "Stump": 3751024882, "Sunflower": 3751025004,
    "Mountain Top": 15617806300,
    # collectables
    "Honey Dispenser": 1472108394, "Treat Dispenser": 2028574370, "Blueberry Dispenser": 2028453814,
    "Strawberry Dispenser": 1952740636, "Coconut Dispenser": 3012679528, "Glue Dispenser": 2504973496,
    "Royal Jelly Dispenser": 1471854120, "Ant Pass": 2060626836, "Robo Pass": 17047440814,
    # boosters
    "Blue Field Booster": 1442863427, "Red Field Booster": 1442859169, "Mountain Top Booster": 3877732891,
    # boss
    "Stump Snail": 15460476476, "Mondo Chick": 4866023963,
    # quêtes
    "Polar Bear": 15460484122, "Black Bear": 4520882173, "Bucko Bee": 1994552302, "Riley Bee": 1994584112,
    # Beesmas
    "Honey Wreath": 6077289006, "Stockings": 15618201939, "Gingerbread House": 6077173351,
    "Snow Machine": 6087907829, "Gummy Beacon": 1838129181,
    # décor de l'appli
    "page:gather": 3751025004, "page:hive": 15451172818, "page:collect": 1472108394,
    "page:boost": 1442863427, "page:quests": 2652424756, "page:beesmas": 6077173351,
    "page:paths": 3690982809, "honey": 1472108394, "bag": 1436824382,
}
_ID_FILES = None


def has_game_pictures():
    """Vrai si tu as mis des images du jeu (pour aligner les listes où certaines manquent)."""
    _by_id(0)
    return bool(_ID_FILES) or (os.path.isdir(GAME_DIR) and bool(os.listdir(GAME_DIR)))


def _by_id(asset_id):
    """Fichier « … [asset_id].png » dans assets/ ou ses sous-dossiers game/ et fields/."""
    global _ID_FILES
    if _ID_FILES is None:
        _ID_FILES = {}
        for folder in (ASSETS, GAME_DIR, os.path.join(ASSETS, "fields")):
            try:
                names = os.listdir(folder)
            except OSError:
                continue
            for fname in names:
                if "[" in fname and fname.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                    num = fname.rsplit("[", 1)[1].split("]", 1)[0]
                    if num.isdigit():
                        _ID_FILES.setdefault(int(num), os.path.join(folder, fname))
    path = _ID_FILES.get(asset_id)
    if not path:
        return None
    try:
        img = Image.open(path).convert("RGBA")
    except OSError:
        return None
    side = max(img.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
    return square


# Autres noms acceptés pour tes images (nom de fichier sans espaces ni majuscules)
# Sans image à son nom, ces éléments prennent ton image de…
SAME_PICTURE = {"Honey Dispenser": "Honey", "Honeystorm": "Honey", "honey": "Honey",
                "Royal Jelly Dispenser": "Royal Jelly"}

IMAGE_ALIASES = {
    "bag": ["backpack"], "Bag": ["backpack"], "Extreme Memory Match": ["extremememory"],
    "Mega Memory Match": ["megamemory"], "Normal Memory Match": ["normalmemory", "memorymatch"],
    "Winter Memory Match": ["wintermemory"], "Night Memory Match": ["nightmemory"],
    "Robo Bear Party De-Level": ["robobeardaparty", "robobearparty", "robobear"],
    "Honey Wreath": ["wreath"], "Rhino Beetles": ["rhino"],
}


_NOISE = ("hivesticker", "nectar", "icon", "bss")


def _norm(text):
    return "".join(ch for ch in text.lower() if ch.isalnum())


def _core(text):
    """Nom sans les mots en trop des fichiers du wiki (« Hivesticker_comforting_nectar_icon »)."""
    t = _norm(text)
    for w in _NOISE:
        t = t.replace(w, "")
    return t


def _find_image(folder, name):
    """Image de `folder` dont le nom correspond à `name`, sans tenir compte des espaces, « _ »,
    « - », majuscules ni du pluriel (Ladybug.png va pour « Ladybugs »)."""
    if not os.path.isdir(folder):
        return None
    base = _norm(name)
    want = {base, base.rstrip("s"), _core(name)} | {_norm(a) for a in IMAGE_ALIASES.get(name, [])}
    want.discard("")
    for fname in sorted(os.listdir(folder)):
        stem, ext = os.path.splitext(fname)
        if fname.startswith(".") or ext.lower() in (".txt", ".md", ".zip", ".json"):
            continue                                  # (extension mal tapée, ex. .ong : acceptée)
        st = _norm(stem)
        if st in want or st.rstrip("s") in want or _core(stem) in want:
            try:
                img = Image.open(os.path.join(folder, fname)).convert("RGBA")
            except OSError:
                return None
            bbox = img.getchannel("A").getbbox()          # enlève le vide autour
            if bbox:
                img = img.crop(bbox)
            side = max(img.size)
            square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
            square.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
            return square
    return None


# Images de Natro (nm_image_assets, dans natro/images/natro.zip) utilisées comme icônes quand tu
# n'as pas mis ta propre image du jeu
NATRO_ICONS = {
    "Wealth Clock": "statmonitor/pBMclock", "Mondo Chick": "statmonitor/pBMmondo",
    "Haste": "statmonitor/pBMhaste", "Focus": "statmonitor/pBMfocus",
    "Ant Pass": "gui/hBitmapsSBT__AntPass", "King Beetle": "gui/kingbeetleamu",
    "Coconut Crab": "files/ptimers/fields/coconut", "Field dice": "gui/hBitmapsSBT__FieldDice",
    "Glitter": "gui/hBitmapsSBT__Glitter", "Free field booster": "statmonitor/pBMboost",
    "Sticker Stack": "statmonitor/pBMblessing", "Bag": "statmonitor/pBMbloat",
    "Honey Wreath": "statmonitor/pBMfestivemark", 
    "Night Memory Match": "statmonitor/pBMmelody", "Vicious Bee": "statmonitor/pBMfocus",
    "Comforting": "statmonitor/pBMComforting", "Motivating": "statmonitor/pBMMotivating",
    "Satisfying": "statmonitor/pBMSatisfying", "Refreshing": "statmonitor/pBMRefreshing",
    "Invigorating": "statmonitor/pBMInvigorating", "Baby Love": "statmonitor/pBMbabylove",
    # distributeurs : l'objet qu'ils donnent
    "Blueberry Dispenser": "gui/hBitmapsSBT__BlueBerry", "Strawberry Dispenser": "gui/hBitmapsSBT__StrawBerry",
    "Glue Dispenser": "gui/hBitmapsSBT__Glue", "Beesmas": "gui/beesmas",
    "Blue Field Booster": "statmonitor/pBMboost", "Red Field Booster": "statmonitor/pBMboost",
    "Mountain Top Booster": "statmonitor/pBMboost", "Polar Bear": "statmonitor/pBMbear",
    "Black Bear": "statmonitor/pBMbear", "Brown Bear": "statmonitor/pBMbear",
    "Stump Snail": "files/ptimers/fields/stump", "Coconut Dispenser": "files/ptimers/fields/coconut",
    # icônes des pages
    "page:gather": "files/ptimers/fields/sunflower", "page:collect": "statmonitor/pBMclock",
    "page:boost": "statmonitor/pBMboost", "page:quests": "statmonitor/pBMbear",
    "page:beesmas": "statmonitor/pBMfestivemark", "page:planters": "statmonitor/pBMPlanterOfPlenty", "Discord": "gui/discordgui", "Updates": "gui/githubgui",
    "Timer": "statmonitor/pBMTimer",
}
# Pour le reste : une pastille ronde aux couleurs du thème avec les initiales, pour qu'il y ait
# une image partout (tu peux toujours mettre la tienne dans assets/game/<nom>.png).
BADGE_COLORS = {
    "dispenser": (234, 179, 8), "beesmas": (220, 38, 38), "memory": (124, 58, 237), "mob": (22, 163, 74),
    "boss": (194, 65, 12), "machine": (37, 99, 235), "other": (71, 85, 105),
}
BADGE_KIND = {
    "Ladybugs": "mob", "Rhino Beetles": "mob", "Spider": "mob", "Mantis": "mob", "Scorpions": "mob",
    "Werewolf": "mob", "Stump Snail": "boss", "Bucko Bee": "machine", "Riley Bee": "beesmas", "Robo Pass": "machine", "Sticker Printer": "machine",
    "Blender": "machine", "Wind Shrine": "machine", "Normal Memory Match": "memory",
    "Mega Memory Match": "memory", "Extreme Memory Match": "memory", "Winter Memory Match": "memory",
}
_BADGE_CACHE = {}


def badge_icon(name, size=56):
    """Pastille dessinée : rond de couleur (selon le genre de chose) + initiales en blanc."""
    key = (name, size)
    if key in _BADGE_CACHE:
        return _BADGE_CACHE[key]
    kind = BADGE_KIND.get(name)
    if kind is None:
        low = name.lower()
        kind = ("dispenser" if "dispenser" in low else "memory" if "memory" in low else
                "beesmas" if any(w in low for w in ("stocking", "feast", "gingerbread", "snow", "candle",
                                                     "samovar", "lid art", "gummy", "robo bear", "wreath"))
                else "other")
    c = BADGE_COLORS[kind]
    S2 = size * 4
    img = Image.new("RGBA", (S2, S2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([2, 2, S2 - 3, S2 - 3], radius=S2 // 3, fill=c + (255,),
                        outline=tuple(max(v - 40, 0) for v in c) + (255,), width=max(S2 // 24, 2))
    words = [w for w in name.replace("-", " ").split() if w[0].isalnum()]
    text = "".join(w[0] for w in words[:2]).upper() or "?"
    try:
        from PIL import ImageFont
        f = ImageFont.truetype(os.path.join(UI_FONTS, "Geist-Bold.ttf"), int(S2 * (0.46 if len(text) > 1 else 0.56)))
    except OSError:
        from PIL import ImageFont
        f = ImageFont.load_default()
    d.text((S2 / 2, S2 / 2), text, font=f, fill=(255, 255, 255, 255), anchor="mm")
    _BADGE_CACHE[key] = img.resize((size, size), Image.LANCZOS)
    return _BADGE_CACHE[key]


def natro_icon(name):
    """Icône tirée des images de Natro : objets du Blender / Wind Shrine, planteurs, buffs…"""
    from .vision import _natro_image
    key = name.replace(" ", "").replace("-", "")
    tries = [NATRO_ICONS[name]] if name in NATRO_ICONS else []
    tries += [f"gui/hBitmapsSBT__{key}", f"statmonitor/pBM{key}",       # icônes de l'interface de Natro
              f"files/ptimers/planters/{key.lower()}", f"files/ptimers/nectars/{key.lower()}"]
    for t in tries:
        try:
            img = _natro_image(t).convert("RGBA")
        except (KeyError, OSError):
            continue
        side = max(img.size)
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
        return square
    return None


def game_icon(name, size=40):
    """Ton image du jeu pour `name` (assets/game/<nom>.png), sinon l'image de Natro s'il y en a
    une, sinon None. Tes images restent sur ton PC : le dossier n'est jamais publié."""
    key = (name, size)
    if key not in _GAME_CACHE:
        img = _find_image(GAME_DIR, name)
        if img is None and name in SAME_PICTURE:          # ex. ton Honey.png pour le Honey Dispenser
            img = _find_image(GAME_DIR, SAME_PICTURE[name])
        if img is None and name in ASSET_IDS:
            img = _by_id(ASSET_IDS[name])
        if img is None and name in DRAWN:
            img = DRAWN[name]()                       # dessinée par Natrux (miel, Royal Jelly…)
        if img is None:
            img = natro_icon(name)
        if img is None:
            img = _natro_field(name)                  # les champs (Vicious Bee…)
        _GAME_CACHE[key] = img.resize((size, size), Image.LANCZOS) if img is not None else None
    return _GAME_CACHE[key]


def _natro_field(field):
    """Icône du champ dans les images de Natro (files/ptimers/fields/<champ>.png)."""
    from .vision import _natro_image
    try:
        return _natro_image(f"files/ptimers/fields/{field.lower()}").convert("RGBA")
    except (KeyError, OSError):
        return None


def field_icon(field, size=64):
    """Image PIL (RGBA) de l'icône du champ (la tienne si elle existe, sinon dessinée)."""
    key = (field, size)
    if key not in _CACHE:
        custom = _custom(field)
        if custom is None and field in ASSET_IDS:
            custom = _by_id(ASSET_IDS[field])
        if custom is None:
            custom = _natro_field(field)
        if custom is not None:
            _CACHE[key] = custom.resize((size, size), Image.LANCZOS)
            return _CACHE[key]
        img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        ring = RING[POLLEN.get(field, "white")]
        d.rounded_rectangle([2, 2, S - 3, S - 3], radius=28, fill=BG, outline=ring, width=7)
        _draw(d, field)
        _CACHE[key] = img.resize((size, size), Image.LANCZOS)
    return _CACHE[key]
