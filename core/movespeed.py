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


# Each mask describes the rightmost digit in a 38 px Sober buff tile.
# Rows 24..34, columns 26..34, row-major, brightest pixels set (2..9, 0).
_STACK_MASKS = (
    0x1f9860321038383131b01feff, 0x1f18c06671388c3201319fc38,
    0x6767a6d36b3719feff033dbed, 0x3f980f87f11805f2f3039f8f1,
    0x4ec666760be1fcc641319fc38, 0x3f80ce466124b39bc9e4f67b7,
    0x1f18cc63e1f18c8241318f838, 0x1fcc641319fc3f83f3731b9c9,
    0x1f8c6c16cb65b2d96098cfd1c,
)


def stack_count(tile, offset=0):
    """Read the outlined counter on a known runner tile, even as its timer drains."""
    # Newly collected buffs animate upward by up to two pixels.
    strip = tile[22 - offset:35 - offset, 25:36, :3].mean(axis=2) > 175
    windows = np.stack([strip[y:y+11, x:x+9] for y in range(3) for x in range(3)])
    packed = np.packbits(windows.reshape(9, -1), axis=1)
    # np.packbits pads each 99-bit window with five trailing zeros.
    bits = [int.from_bytes(row.tobytes(), "big") >> 5 for row in packed]
    distance, count = min(((b ^ m).bit_count(), n) for b in bits for n, m in enumerate(_STACK_MASKS, 2))
    # Reject blank tiles and background edges with under 80 matching pixels.
    return count if distance <= 19 else 1


def _tiles(area):
    # Movement captures start four pixels below the top of the buff icons.
    n = area.shape[1] // 38
    return area[:34, :38*n, :3].reshape(34, n, 38, 3).transpose(1, 0, 2, 3)


def haste_sober(area):
    """Count distinct runners on the icon grid, ignoring background brightness."""
    if np is None or area.shape[0] < 34:
        return 0, False
    tiles = _tiles(area)
    # The shaded head, body and both arms share a stable grey gradient.
    samples = tiles[:, [3, 6, 9, 13, 16, 11, 12], [23, 23, 21, 20, 21, 11, 31]].astype(np.int16)
    delta = samples - np.array([159, 151, 145, 137, 130, 140, 145])[:, None]
    close = ((delta >= -26) & (delta <= 6)).all(axis=2)
    head_edge = np.ptp(tiles[:, 5, 16:31, 1], axis=1) > 13
    gradient = np.ptp(delta[:, :5].mean(axis=2), axis=1) < 21
    runners = np.flatnonzero(head_edge & gradient & (close.sum(axis=1) >= 6))
    if not len(runners):
        return 0, False
    return stack_count(tiles[runners[0]], offset=4), len(runners) > 1


def _bear_face(area):
    """Match two dark eyes and a nose on a lighter muzzle across morph variants."""
    if area.shape[0] < 34:
        return False
    tiles = _tiles(area)
    left, right, bridge, nose, muzzle = tiles[:, [12, 12, 12, 30, 26], [14, 24, 19, 19, 19]].mean(axis=2).T
    eyes = (left < 75) & (right < 75) & (abs(left - right) < 20)
    eyes &= bridge > np.maximum(left, right) + 20
    return bool(np.any(eyes & (nose < 85) & (muzzle > 135) & (muzzle - nose > 75)))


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
    bear = _bear_face(area) or any(_find(area, b, variation=16, **band) is not None for b in BEARS)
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
