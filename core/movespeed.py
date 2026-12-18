"""Vitesse réelle du joueur (lib/Walk.ahk de Natro Macro, « NewWalk »).

Les trajets de Natro sont écrits en tuiles. Sans correction, on les convertit en temps avec la
vitesse réglée (Hive → Move speed) ; mais avec Haste, Coconut Haste, Haste+, une transformation
en ours, Oil ou Super Smoothie le joueur va plus vite et dépasse sa cible (et finit par exemple
coincé dans une boutique). Comme Natro, on lit les buffs en haut de l'écran pendant la marche et
on avance au rythme de la vitesse réelle."""
import base64
import io

from PIL import Image

from . import vision as V
from .walk_data import BUFFS, DIGITS

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None


def _png(b64):
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGBA")


def _solid(w, h, rgb):
    return Image.new("RGBA", (w, h), rgb + (255,))


_T = {}


def _tpl(key):
    if key not in _T:
        if key == "Haste":
            im = _solid(10, 1, (0xf0, 0xf0, 0xf0))
        elif key == "Melody":
            im = _solid(3, 2, (0x24, 0x24, 0x24))
        elif key == "HastePlus":
            im = _solid(20, 1, (0xed, 0xdb, 0x4c))
        elif isinstance(key, int):
            im = _png(DIGITS[key])
        else:
            im = _png(BUFFS[key])
        _T[key] = V.Template(f"walk-{key}", im)
    return _T[key]


BEARS = ("BearBrown", "BearBlack", "BearPanda", "BearPolar", "BearGummy", "BearScience", "BearMother")


def _find(area, key, x1=0, y1=0, x2=None, y2=None, variation=0):
    """Gdip_ImageSearch de Natro dans un rectangle (bornes incluses). (x, y) dans `area` ou None."""
    H, W = area.shape[:2]
    x1, y1 = max(int(x1), 0), max(int(y1), 0)
    x2 = W - 1 if x2 is None else min(int(x2), W - 1)
    y2 = H - 1 if y2 is None else min(int(y2), H - 1)
    if x2 < x1 or y2 < y1:
        return None
    pos = V.find(area[y1:y2 + 1, x1:x2 + 1], _tpl(key), variation)
    return None if pos is None else (pos[0] + x1, pos[1] + y1)


def base_speed(movespeed):
    """Vitesse sans les bonus permanents (Hasty Guard ×1,1, Gifted Hasty ×1,15), comme Natro."""
    both = (round(movespeed * 1000) % 1265 == 0) or (round((movespeed + 0.005) * 1000) % 1265 == 0)
    hasty_guard = both or (movespeed * 1000) % 1100 < 1e-5
    gifted_hasty = both or (movespeed * 1000) % 1150 < 1e-5
    div = 1.265 if both else (1.1 if hasty_guard else (1.15 if gifted_hasty else 1))
    return round(movespeed / div), hasty_guard, gifted_hasty


def haste_stacks(strip):
    """Piles de haste (0 = pas de haste) et coconut haste, sur une bande de 30 px (Natro)."""
    x, haste, first = 0, 0, None
    for _ in range(3):                          # melody, haste, coconut haste
        pos = _find(strip, "Haste", x, 14, variation=6)
        if pos is None:
            break
        hx, hy = pos
        if _find(strip, "Melody", hx + 2, 0, hx + max(16, 2 * hy - 24), hy, 12) is None:
            haste += 1
            if first is None:
                first = (hx, hy)
        x = hx + max(2 * hy - 14, 1)
    coconut = haste == 2
    if haste:
        x1, y1 = first
        haste = 1
        for d in range(9, 0, -1):               # 9 … 2, puis 1 (= « x10 »)
            if _find(strip, d, x1 + 2 * y1 - 44, max(0, y1 - 18), x1 + 2 * y1 - 14, y1 - 1) is not None:
                haste = 10 if d == 1 else d
                break
    return haste, coconut


def haste_sober(area):
    """Haste (et coconut haste) reconnue d'après la vraie icône sous Sober : fond gris clair
    neutre exact (240,240,240) avec le bonhomme qui court en gris moyen, et le nombre de piles
    « x2 »…« x10 » en blanc (243) en bas à droite. Le cadre « E » (238,238,242, pas neutre), le
    bouton « ? » (blanc pur) et l'icône des notes (presque pas de gris) ne passent pas.
    Renvoie (piles de haste, coconut haste)."""
    if np is None or area.shape[0] < 20:
        return 0, False
    r, g, b = area[..., 0], area[..., 1], area[..., 2]
    neutral = (np.abs(r - g) <= 1) & (np.abs(g - b) <= 1)
    light = (neutral & (np.abs(r - 240) <= 2)).sum(axis=0)
    grey = (neutral & (r >= 110) & (r <= 165)).sum(axis=0)
    W, win = area.shape[1], 36
    if W <= win:
        return 0, False
    cl = np.concatenate(([0], np.cumsum(light)))
    cg = np.concatenate(([0], np.cumsum(grey)))
    L = cl[win:] - cl[:-win]
    G = cg[win:] - cg[:-win]
    ok = (L >= 200) & (G >= 120) & (G >= 0.25 * L)
    icons = []
    x = 0
    while x < len(ok):
        if ok[x]:
            s = x
            while x < len(ok) and ok[x]:
                x += 1
            best = s + int(np.argmax(G[s:x]))
            # Un trou passager peut couper en deux les fenêtres d'une même icône : on ne la
            # recompte que si son pic est à au moins une largeur de fenêtre du précédent.
            if not icons or best - icons[-1] >= win:
                icons.append(best)
        x += 1
    if not icons:
        return 0, False
    x0 = icons[0]
    icon = area[:, max(x0 - 4, 0):min(x0 + win + 6, W)]
    stacks = 1
    for d in range(9, 0, -1):                   # 9 … 2, puis 1 (= « x10 »), couleur exacte comme Natro
        if _find(icon, d, icon.shape[1] // 2 - 6, icon.shape[0] // 3) is not None:
            stacks = 10 if d == 1 else d
            break
    return stacks, len(icons) >= 2


def buffs(area):
    """`area` : de 40 à 80 px sous la barre du haut. Natro lit 30 px à partir de 48 px ; sous
    Sober les icônes sont quelques pixels plus haut, donc on essaie aussi 46 et 44 px.
    Renvoie (piles de haste, coconut haste, haste+, ours, oil, smoothie)."""
    haste, coconut = haste_sober(area)
    band = dict(y1=25, y2=38)                   # lignes 25 à 27 de Natro, avec de la marge
    # sous Sober les couleurs des icônes diffèrent un peu de Windows : tolérance plus large que
    # Natro (vérifié sur une vraie capture : ours brun trouvé à 15, rien de faux à 16)
    haste_plus = _find(area, "HastePlus", variation=8, **band) is not None
    oil = _find(area, "Oil", variation=10, **band) is not None
    smoothie = _find(area, "Smoothie", variation=10, **band) is not None
    bear = any(_find(area, b, variation=16, **band) is not None for b in BEARS)
    return haste, coconut, haste_plus, bear, oil, smoothie


def describe(b):
    haste, coconut, haste_plus, bear, oil, smoothie = b
    parts = []
    if haste:
        parts.append(f"haste x{haste}")
    for on, name in ((coconut, "coconut haste"), (haste_plus, "haste+"), (bear, "bear morph"),
                     (oil, "oil"), (smoothie, "super smoothie")):
        if on:
            parts.append(name)
    return ", ".join(parts)


AREA_TOP, AREA_H = 40, 40                       # bande lue, sous la barre du haut


def speed(movespeed, b, haste_cap=0):
    """Formule de Natro. `b` = résultat de buffs()."""
    base, hasty_guard, gifted_hasty = base_speed(movespeed)
    haste, coconut, haste_plus, bear, oil, smoothie = b
    return ((base + (10 if coconut else 0) + (4 if bear else 0))
            * (1.1 if hasty_guard else 1) * (1.15 if gifted_hasty else 1)
            * (1 + max(0, haste - haste_cap) * 0.1) * (2 if haste_plus else 1)
            * (1.2 if oil else 1) * (1.25 if smoothie else 1))
