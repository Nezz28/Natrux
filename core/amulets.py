"""Fenêtre des amulettes (Ant Challenge, King Beetle, Stump Snail) : « Keep Old » ou « Replace ».

Trois réglages, pour chaque amulette (cfg["amulets"]) :
- "keep" : garde toujours l'ancienne (Keep Old) ;
- "best" : lit les deux amulettes (tesseract) et prend la nouvelle seulement si elle est au moins
  aussi bonne partout et meilleure quelque part ; si c'est mitigé ou illisible, laisse la fenêtre
  au joueur et le prévient sur Discord ;
- "me" : laisse toujours la fenêtre au joueur (comme « Do Nothing » dans Natro) et le prévient.
"""
import difflib
import re
import time

import numpy as np

MODES = ["keep", "best", "me"]
LABELS = {"keep": "Keep old", "best": "Best one", "me": "I choose"}
KINDS = ["Ant", "King Beetle", "Shell"]

# Statistiques des amulettes de Bee Swarm (pour corriger ce que tesseract lit de travers)
STATS = [
    "Convert Rate", "Player Movespeed", "Movespeed", "Critical Chance", "Critical Power",
    "Super-Crit Chance", "Super-Crit Power", "Red Pollen", "Blue Pollen", "White Pollen", "Pollen",
    "Bee Gather Pollen", "Capacity", "Instant Conversion", "Instant Red Conversion",
    "Instant Blue Conversion", "Instant White Conversion", "Bee Ability Rate", "Bee Ability Pollen",
    "Honey From Tokens", "Bee Attack", "Red Bee Attack", "Blue Bee Attack", "Colorless Bee Attack",
    "Bee Movespeed", "Jump Power", "Honey Per Pollen", "Bond From Treats", "Loot Luck",
    "Red Bomb Pollen", "Blue Bomb Pollen", "White Bomb Pollen", "Convert Rate At Hive",
    "Max Haste Stacks", "Ability Token Lifespan", "Instant Bomb Conversion",
]


# ------------------------------------------------------------------ repérage à l'écran
def find_window(f):
    """Bouton rouge « Keep Old », bouton vert « Replace » juste à droite, sous le panneau jaune.
    Renvoie {"keep": (x0, y0, x1, y1), "replace": (...)} en pixels de l'image, ou None."""
    H, W = f.shape[:2]
    x0, x1 = max(W // 2 - 320, 0), min(W // 2 + 320, W)
    y0, y1 = H // 5, int(H * 0.9)
    a = f[y0:y1, x0:x1, :3].astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    red = (r > 150) & (g < 90) & (b < 90) & (r - g > 90)
    green = (g > 100) & (r < 90) & (b < 110) & (g - r > 50)
    yellow = (r > 200) & (g > 160) & (b < 140) & (r - b > 90)
    rows = np.nonzero(red.sum(1) >= 50)[0]
    if rows.size == 0:
        return None
    bands, start = [], rows[0]
    for i in range(1, rows.size + 1):
        if i == rows.size or rows[i] != rows[i - 1] + 1:
            bands.append((start, rows[i - 1]))
            if i < rows.size:
                start = rows[i]
    for ra, rb in bands:
        h = rb - ra + 1
        if not 14 <= h <= 90:
            continue
        cols = np.nonzero(red[ra:rb + 1].sum(0) >= h * 0.5)[0]
        if cols.size < 50:
            continue
        ca, cb = cols[0], cols[-1]
        if cb - ca > 320:
            continue
        gx0 = cb + 2
        # « Replace » a la même largeur que « Keep Old » : ne pas déborder sur l'herbe verte derrière
        gzone = green[ra:rb + 1, gx0:min(gx0 + int((cb - ca) * 1.15) + 4, green.shape[1])]
        gcols = np.nonzero(gzone.sum(0) >= h * 0.5)[0] if gzone.size else np.array([])
        if gcols.size < 40:
            continue
        top = max(ra - 200, 0)
        if yellow[top:ra, ca:cb + 1].sum() < (cb - ca) * 10:
            continue
        return {"keep": (x0 + ca, y0 + ra, x0 + cb, y0 + rb),
                "replace": (x0 + gx0 + gcols[0], y0 + ra, x0 + gx0 + gcols[-1], y0 + rb)}
    return None


def kind_of(f, win):
    """Quelle amulette ? Lu dans le titre de la fenêtre (« Diamond Ant Amulet »…) : "Ant",
    "King Beetle", "Shell", ou "" si on ne sait pas."""
    from PIL import Image
    from . import report
    if not report.ocr_available():
        return ""
    x0, by0, x1 = win["keep"][0], win["keep"][1], win["replace"][2]
    # tout le panneau en texte épars, puis seulement la bande du titre
    for top, bottom, psm in ((300, 0, 11), (260, 178, 6)):
        area = f[max(by0 - top, 0):max(by0 - bottom, 0), max(x0 - 15, 0):x1 + 15, :3]
        if not area.size:
            continue
        txt = report.ocr_text(Image.fromarray(area.clip(0, 255).astype("uint8")), psm)
        m = re.search(r"\b(ant|beetle|shell)\s+amulet", txt, re.I)
        if m:
            return {"ant": "Ant", "beetle": "King Beetle", "shell": "Shell"}[m[1].lower()]
    return ""


def center(box):
    return (box[0] + box[2]) // 2, (box[1] + box[3]) // 2


# ------------------------------------------------------------------ lecture des deux amulettes
def _stats_area(f, win, which):
    """Zone des statistiques au-dessus d'un bouton : du bandeau « Old: » / « New: » au bouton."""
    x0, by0, x1, _ = win[which]
    a = f[:, :, :3].astype(np.int16)
    top = max(by0 - 260, 0)
    head = None
    for y in range(by0 - 6, top, -1):          # en remontant : le bandeau coloré « Old » / « New »
        row = a[y, x0:x1 + 1]
        r, g, b = row[:, 0], row[:, 1], row[:, 2]
        tinted = ((r > 190) & (g < 175) & (b < 170)) if which == "keep" else ((g > 150) & (r < 150) & (b < 150))
        if tinted.mean() > 0.6:
            head = y
            break
    y0 = head + 2 if head is not None else by0 - 4 * (win[which][3] - by0)
    pad = (x1 - x0) // 12
    return f[max(y0, 0):by0 - 3, max(x0 - pad, 0):x1 + pad]


def _parse(text):
    """« +91% Convert Rate\\n+2 Player Movespeed… » → {"Convert Rate": 91.0, "Player Movespeed": 2.0}."""
    lines, cur = [], ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        line = re.sub(r"^[*+#xX×]\s*", "+", line)
        if re.match(r"^\+?\s*\d", line):
            if cur:
                lines.append(cur)
            cur = line
        elif cur:
            cur += " " + line                     # suite d'une ligne coupée (« Convert / Rate »)
    if cur:
        lines.append(cur)
    out = {}
    for line in lines:
        m = re.match(r"^\+?\s*(\d+(?:[.,]\d+)?)\s*(%?)\s*([A-Za-z][A-Za-z \-]+)", line)
        if not m:
            continue
        name = " ".join(m[3].split())
        hit = difflib.get_close_matches(name.title(), STATS, n=1, cutoff=0.55)
        if not hit:
            continue
        out[hit[0]] = float(m[1].replace(",", "."))
    return out


def read(f, win):
    """(anciennes stats, nouvelles stats), ou (None, None) si on ne peut pas lire."""
    from PIL import Image
    from . import report
    if not report.ocr_available():
        return None, None
    res = []
    for which in ("keep", "replace"):
        area = _stats_area(f, win, which)
        if area.size == 0:
            return None, None
        txt = report.ocr_text(Image.fromarray(area.clip(0, 255).astype("uint8")), 6)
        res.append(_parse(txt))
    old, new = res
    if not old or not new:
        return None, None
    return old, new


def compare(old, new):
    """"replace" si la nouvelle est au moins aussi bonne partout et meilleure quelque part,
    "keep" si elle n'est meilleure nulle part, sinon "mixed"."""
    keys = set(old) | set(new)
    better = [k for k in keys if new.get(k, 0) > old.get(k, 0)]
    worse = [k for k in keys if new.get(k, 0) < old.get(k, 0)]
    if better and not worse:
        return "replace"
    if not better:
        return "keep"
    return "mixed"


def describe(stats):
    return ", ".join(f"+{v:g}{'' if k in ('Player Movespeed', 'Movespeed', 'Jump Power', 'Max Haste Stacks') else '%'} {k}"
                     for k, v in stats.items())


# ------------------------------------------------------------------ réglages
def mode(cfg, kind):
    am = cfg.setdefault("amulets", {})
    if kind in KINDS:
        if kind not in am:
            legacy = cfg.get("ant", {}).get("amulet") if kind == "Ant" else None
            am[kind] = "best" if legacy == "replace" else "keep"
        return am[kind]
    # fenêtre trouvée sans savoir d'où elle vient (reconnexion…) : le réglage le plus prudent
    modes = {mode(cfg, k) for k in KINDS}
    return "me" if "me" in modes else "best" if "best" in modes else "keep"
