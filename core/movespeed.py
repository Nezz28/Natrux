"""Vitesse réelle du joueur (lib/Walk.ahk de Natro Macro, « NewWalk »).

Les trajets de Natro sont écrits en tuiles. Sans correction, on les convertit en temps avec la
vitesse réglée (Hive → Move speed) ; mais avec Haste, Coconut Haste, Haste+, une transformation
en ours, Oil ou Super Smoothie le joueur va plus vite et dépasse sa cible (et finit par exemple
coincé dans une boutique). Comme Natro, on lit les buffs en haut de l'écran pendant la marche et
on avance au rythme de la vitesse réelle."""
import base64
import io
import os
import threading

from PIL import Image

from . import vision as V
from .config import SETTINGS_DIR
from .walk_data import BUFFS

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
        if key == "HastePlus":
            im = _solid(20, 1, (0xed, 0xdb, 0x4c))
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


# --- Haste sous Sober ---------------------------------------------------------------------------
# L'icône fait 38 × 38 px. Son fond gris clair (240) se vide par le haut pendant les 20 s du buff,
# mais ses dernières lignes restent pleines jusqu'à la fin ; le bonhomme, lui, est presque opaque :
# son torse garde le même dégradé de gris quel que soit le décor derrière. On cherche donc un coin bas
# gauche clair ET ce torse. Avant, il fallait beaucoup de fond clair : dès que l'icône se vidait la
# Haste n'était plus vue (×10 lue comme « rien », on marchait deux fois trop loin), et la note de
# musique collée à une icône grise passait pour une Haste.
ICON = 38
_TOP = 4                                        # la bande commence 4 lignes sous le haut des icônes
_CORNER_ROWS, _CORNER_W = slice(35 - _TOP, 38 - _TOP), 9
_TORSO_ROWS, _TORSO_COLS = range(8, 20), range(21, 25)
# torse sur fond plein, lignes 8 à 19 (captures de décembre 2026) ; fond vidé : 5 à 18 de moins
_TORSO = (157, 153, 151, 150, 148, 145, 143, 142, 140, 137, 136, 132)


def white_icons(area):
    """Icônes à fond gris clair de la barre : [(x, "haste" | "melody" | "other", piles)], de gauche à
    droite. `piles` : 1 à 10 pour la Haste, None si un nombre est écrit mais illisible."""
    if np is None or area.shape[0] < 38 - _TOP:
        return []
    a = np.asarray(area[..., :3], dtype=np.float32)
    W = a.shape[1]
    if W < ICON:
        return []
    low = a[_CORNER_ROWS]
    # coin bas gauche clair et uni (un écran un peu rougi par un coup reste accepté)
    flat = (low.max(axis=0) - low.min(axis=0)).max(axis=1) <= 3
    # le fond d'une icône est à 240 : plus blanc, c'est la neige du décor devant un mur gris
    light = flat & (low.min(axis=(0, 2)) >= 170) & (low.min(axis=(0, 2)) <= 246)
    ref = low[1]
    out, x = [], 0
    run = np.zeros(W + 1, dtype=np.int32)
    for c in range(W - 1, -1, -1):              # longueur du coin uni qui commence en c
        if light[c]:
            run[c] = run[c + 1] + 1 if (c + 1 < W and light[c + 1]
                                        and np.abs(ref[c] - ref[c + 1]).max() <= 2) else 1
    while x <= W - ICON:
        if run[x] < _CORNER_W:
            x += 1
            continue
        kind = None
        if _is_haste(a, x, ref[x]):
            kind = "haste"
        elif np.abs(ref[x] - 240).max() <= 3 and (x == 0 or not light[x - 1] or (out and x - out[-1][0] == ICON)):
            kind = _other_white(a, x)
        if kind is None:
            x += 1
            continue
        out.append((x, kind, _stacks(a, x) if kind == "haste" else 1))
        x += ICON
    return out


HASTE_S = 20.0                                  # durée d'une Haste : son fond se vide en 20 s


def haste_left(area, x):
    """Secondes de Haste restantes, d'après la hauteur du fond clair de l'icône qui commence en `x`
    (18 au plus : les 4 premières lignes de l'icône ne sont pas dans la bande)."""
    a = np.asarray(area[:38 - _TOP, x + 1:x + 10, :3], dtype=np.float32)
    # le fond se vide par le haut : la première ligne qui a encore du fond clair (un bras ou une jambe
    # peut couvrir une ligne ou deux, l'erreur est alors d'une seconde au plus, et vers le court)
    full = (np.abs(a - a[36 - _TOP, 0]).max(axis=2) <= 8).sum(axis=1) >= 3
    full[36 - _TOP] = True
    return HASTE_S * (38 - _TOP - int(np.argmax(full))) / 38


def _is_haste(a, x, corner):
    """Le torse gris du bonhomme, à sa place dans l'icône qui commence en `x`."""
    r0, r1 = _TORSO_ROWS[0] - _TOP, _TORSO_ROWS[-1] - _TOP + 1
    t = a[r0:r1, x + _TORSO_COLS[0]:x + _TORSO_COLS[-1] + 1] * (240.0 / corner)
    if float((t.max(axis=2) - t.min(axis=2)).mean()) > 16:      # gris, à peine teinté par le décor
        return False
    rows = t.mean(axis=2)
    if float((rows.max(axis=1) - rows.min(axis=1)).max()) > 14:  # uni d'un bord à l'autre
        return False
    d = np.asarray(_TORSO, dtype=np.float32) - rows.mean(axis=1)
    return bool(d.min() >= -6 and d.max() <= 24)


def _other_white(a, x):
    """Autre icône à fond clair : « melody » (la note noire) ou « other » (Coconut Haste chez Natro).
    None si ce n'est pas une icône : neige ou mur blanc du décor."""
    under = a[38 - _TOP:40 - _TOP, x:x + _CORNER_W]
    if under.size and float(np.abs(under - 240).max(axis=2).mean()) < 8:
        return None                             # le blanc continue sous la barre : c'est le décor
    beam = a[7 - _TOP:12 - _TOP, x + 13:x + 29].max(axis=2)
    if float((beam <= 75).mean()) >= 0.3:
        return "melody"
    body = a[8 - _TOP:32 - _TOP, x + 3:x + 35]
    return "other" if float((np.abs(body - body.mean(axis=(0, 1))).max(axis=2) > 25).mean()) > 0.1 else None


def _stacks(a, x):
    """Nombre écrit en bas à droite de l'icône. Pas de nombre : 1 pile. Illisible : None."""
    dark = np.nonzero(a[35 - _TOP, x + 10:x + ICON].max(axis=1) < 150)[0]    # contour noir du nombre
    if len(dark) < 5:
        return 1
    if dark[0] + 10 <= 14:                      # le texte commence plus à gauche : deux chiffres
        return 10
    from . import buffbar
    P = np.pad(a[:38 - _TOP, x:x + ICON], ((_TOP, 0), (0, 0), (0, 0)), mode="edge")
    n = buffbar.stack_count(P)
    return n if n in range(2, 10) else None


def haste_sober(area, icons=None):
    """(piles de Haste, coconut haste). 0 : pas de Haste. None : nombre illisible."""
    icons = white_icons(area) if icons is None else icons
    haste = [n for _x, kind, n in icons if kind == "haste"]
    at = next((x for x, kind, _n in icons if kind == "haste"), 0)
    # Coconut Haste (2 s après une noix de coco) : comme Natro, la deuxième icône claire hors mélodie
    coconut = len(haste) + sum(kind == "other" and (x - at + 1) % ICON <= 2 for x, kind, _n in icons) >= 2
    if not haste:
        return 0, False
    known = [n for n in haste if n is not None]
    return (max(known) if len(known) == len(haste) else None), coconut


MAX_X = 30 * ICON                               # au-delà : le décor (un reflet jaune y passait pour Haste+)


def _haste_plus(area):
    """Haste+ (vitesse × 2) : fond jaune uni dans le coin bas gauche d'une icône, pas ailleurs."""
    pos = _find(area, "HastePlus", variation=8, y1=25, y2=38, x2=MAX_X)
    if pos is None:
        return False
    x = pos[0] // ICON * ICON
    corner = area[_CORNER_ROWS, x:x + _CORNER_W]
    return bool(corner.size and np.abs(corner - np.array((0xed, 0xdb, 0x4c))).max() <= 10)


def buffs(area, icons=None):
    """`area` : 40 px sous la barre du haut (voir AREA_TOP). `icons` : white_icons(area) déjà lu.
    Renvoie (piles de haste, coconut haste, haste+, ours, oil, smoothie)."""
    haste, coconut = haste_sober(area, icons)
    band = dict(y1=25, y2=38, x2=MAX_X)         # lignes 25 à 27 de Natro, avec de la marge
    # sous Sober les couleurs des icônes diffèrent un peu de Windows : tolérance plus large que
    # Natro (vérifié sur une vraie capture : ours brun trouvé à 15, rien de faux à 16)
    haste_plus = _haste_plus(area)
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


# --- Contrôle : seulement si le fichier settings/speed_trace.on existe ------------------------------
_TRACE = {"rows": [], "bars": [], "last": None, "saved": 0.0, "on": None}


def trace(now, icons, b, v, grab_s, area):
    """Garde les vitesses lues et la barre à chaque changement (settings/debug_speed.csv et .png), pour
    vérifier après coup que ce qui a été lu est bien ce qui était affiché."""
    t = _TRACE
    if t["on"] is None:
        t["on"] = os.path.exists(os.path.join(SETTINGS_DIR, "speed_trace.on"))
    if not t["on"]:
        return
    at = next((x for x, kind, _n in icons if kind == "haste"), "")
    t["rows"].append(f"{now:.2f},{at},{b[0]},{int(b[1])},{int(b[2])},{int(b[3])},{v:.1f},{grab_s:.3f}")
    key = (at == "", any(n is None for _x, _kind, n in icons)) + tuple(b[:4])
    if key != t["last"]:
        t["last"] = key
        t["bars"].append((now, v, np.asarray(area[:38 - _TOP, :26 * ICON]).clip(0, 255).astype(np.uint8)))
    del t["rows"][:-40000], t["bars"][:-400]
    if now - t["saved"] >= 30:
        t["saved"] = now
        threading.Thread(target=_save_trace, args=(list(t["rows"]), list(t["bars"])), daemon=True).start()


def _save_trace(rows, bars):
    """À côté : la marche n'attend pas l'écriture."""
    try:
        with open(os.path.join(SETTINGS_DIR, "debug_speed.csv"), "w", encoding="utf-8") as fh:
            fh.write("t,haste_x,haste,coconut,haste_plus,bear,speed,grab_s\n" + "\n".join(rows) + "\n")
        with open(os.path.join(SETTINGS_DIR, "debug_speed.txt"), "w", encoding="utf-8") as fh:
            fh.writelines(f"{i}: t={at:.2f} speed={v:.1f}\n" for i, (at, v, _im) in enumerate(bars))
        Image.fromarray(np.vstack([im for *_, im in bars])).save(
            os.path.join(SETTINGS_DIR, "debug_speed.png"), compress_level=1)
    except (OSError, ValueError):
        pass
