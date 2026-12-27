"""Lecture de la barre des buffs (en haut à gauche de l'écran) pour le StatMonitor.

Le StatMonitor de Natro cherche de petits morceaux d'icônes au pixel près ; sous Sober les couleurs
ne tombent pas pile, et plusieurs de ces morceaux manquent au pack d'images : Focus, Bomb Combo,
Balloon Aura, Wealth Clock, Inspire, Bubble Bloat et les nectars restaient toujours à 0.

Ici on lit la barre comme un joueur :
- les icônes font 38 × 38 px, l'une à côté de l'autre depuis le bord gauche, 36 px sous la barre
  du haut (offsetY de Natro) — la taille ne change pas avec la résolution ;
- chaque case est comparée aux icônes complètes du StatMonitor (pBMfocus.png…), en ne regardant que
  le dessin : le fond coloré se vide par le haut quand le buff s'épuise (on voit le jeu derrière),
  et le nombre « x10 » couvre le bas ;
- le dessin doit aussi ressortir de ce qui l'entoure (sinon un fond uni de la même couleur que le
  dessin passerait pour lui) ;
- les nombres « x36 », « x3.84 » sont lus avec tesseract, toutes les icônes en une seule fois ;
- la hauteur du fond encore coloré donne le temps restant, donc le % des nectars.
"""
import io
import shutil
import subprocess

import numpy as np
from PIL import Image

SIZE = 38                     # côté d'une icône (px), fixe
TOP = 36                      # haut des icônes sous offsetY
TEXT_ROWS = 13                # lignes du bas où s'écrit le nombre de piles
ACCEPT = 22                   # note maximale (couleurs − contours) pour reconnaître une icône
EDGE_WEIGHT = 40
MAX_ICONS = 60

# icônes de référence (pack d'images de Natro, statmonitor/pBM<nom>.png)
REFS = {
    "boost": "boost", "haste": "haste", "focus": "focus", "bombcombo": "bombcombo",
    "balloonaura": "balloonaura", "inspire": "inspire", "reindeerfetch": "ReindeerFetch",
    "honeymark": "honeymark", "pollenmark": "pollenmark", "festivemark": "festivemark",
    "guiding": "guiding", "melody": "melody", "bear": "bear", "babylove": "babylove",
    "jbshare": "jbshare", "clock": "clock", "mondo": "mondo", "blessing": "blessing",
    "bloat": "bloat", "tideblessing": "tideblessing", "popstar": "popstar",
    "comforting": "Comforting", "motivating": "Motivating", "satisfying": "Satisfying",
    "refreshing": "Refreshing", "invigorating": "Invigorating",
}
_UI_BUFFS = __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.dirname(
    __import__("os").path.abspath(__file__))), "ui", "buffs")
# Tide Power (piles du Tide Popper, 1 par bulle éclatée, jusqu'à 500 puis Tidal Surge)
EXTRA_REFS = {"tidepower": __import__("os").path.join(_UI_BUFFS, "tidepower.png")}
NECTARS = ("comforting", "motivating", "satisfying", "refreshing", "invigorating")
# piles maximales (wiki Bee Swarm Simulator) : une lecture au-delà est fausse
MAX_STACK = {"boost": 10, "haste": 10, "focus": 10, "bombcombo": 10, "balloonaura": 10,
             "inspire": 51, "reindeerfetch": 10, "honeymark": 3, "pollenmark": 3, "clock": 4,
             "mondo": 10, "blessing": 100, "bloat": 6, "tideblessing": 1.2, "popstar": 4.49,
             "tidepower": 500}
DECIMAL = ("bloat", "tideblessing", "popstar")
NO_NUMBER = ("melody", "babylove", "jbshare", "festivemark", "guiding", "bear") + NECTARS
BOOST_COLORS = {"redboost": (0xe4, 0x61, 0x56), "blueboost": (0x58, 0xa4, 0xe4),
                "whiteboost": (0xe6, 0xe6, 0xe6)}

_refs = None


def _load_png(name):
    from .vision import _natro_image
    return _natro_image("statmonitor/" + name)


def _dilate(m, n):
    out = m.copy()
    for _ in range(n):
        d = out.copy()
        d[1:] |= out[:-1]
        d[:-1] |= out[1:]
        d[:, 1:] |= out[:, :-1]
        d[:, :-1] |= out[:, 1:]
        out = d
    return out


def _prepare(rgb, al):
    """Masque du dessin (ni fond, ni transparent, ni zone du nombre) et anneau autour."""
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    bal = np.concatenate([al[0], al[-1], al[:, 0], al[:, -1]])
    if bal.mean() > 0.5:                                    # icône carrée avec un fond uni
        bg = np.median(border[bal], axis=0)
        isbg = np.abs(rgb - bg).max(axis=2) < 40
    else:                                                   # icône détourée (nectars)
        bg = None
        isbg = np.zeros(al.shape, bool)
    fg = al & ~isbg
    fg[SIZE - TEXT_ROWS:, :] = False
    ring = _dilate(fg, 3) & ~_dilate(fg, 1)
    ring[SIZE - TEXT_ROWS:, :] = False
    if bg is not None and ring.sum() and fg.sum():
        contrast = float(np.abs(rgb[fg].mean(0) - rgb[ring].mean(0)).max())
    else:
        contrast = 60.0
    emask = _dilate(fg, 2)
    emask[SIZE - TEXT_ROWS:, :] = False
    return {"rgb": rgb, "fg": fg, "ring": ring, "bg": bg, "contrast": contrast,
            "egrad": _grad(rgb), "emask": emask}


def refs():
    """Icônes de référence ramenées à 38 px (chargées une fois)."""
    global _refs
    if _refs is not None:
        return _refs
    out = {}
    for key, name in REFS.items():
        try:
            im = _load_png("pBM" + name)
        except Exception:  # noqa: BLE001
            continue
        a = np.asarray(im.convert("RGBA").resize((SIZE, SIZE), Image.LANCZOS)).astype(np.float32)
        rgb, al = a[..., :3], a[..., 3] > 200
        if key == "boost":
            # l'icône de Natro mélange pétales rouges et bleus ; en jeu ils sont tous de la couleur
            # du boost : on fait une version par couleur, ce qui donne aussi la couleur
            sat = rgb.max(2) - rgb.min(2)
            petals = al & (sat > 60) & ~(np.abs(rgb - np.array([144, 255, 142])).max(2) < 40)
            for kind, col in BOOST_COLORS.items():
                r2 = rgb.copy()
                r2[petals] = col
                p = _prepare(r2, al)
                p["key"] = "boost"
                p["kind"] = kind
                out[kind] = p
            continue
        p = _prepare(rgb, al)
        p["key"] = key
        out[key] = p
    # icônes que le Stat Monitor de Natro ne connaît pas, prises sur de vraies captures (ui/buffs/)
    for key, path in EXTRA_REFS.items():
        try:
            im = Image.open(path).convert("RGBA").resize((SIZE, SIZE), Image.LANCZOS)
        except OSError:
            continue
        a = np.asarray(im).astype(np.float32)
        p = _prepare(a[..., :3], a[..., 3] > 200)
        p["key"] = key
        out[key] = p
    _refs = out
    return out


def _grad(P):
    L = P.mean(axis=2)
    gx = np.zeros_like(L)
    gy = np.zeros_like(L)
    gx[:, 1:-1] = L[:, 2:] - L[:, :-2]
    gy[1:-1] = L[2:] - L[:-2]
    return np.hypot(gx, gy)


def _edges(gp, ref):
    """Ressemblance des contours (corrélation, -1 à 1) : un fond uni ou le décor du jeu n'a pas
    les contours du dessin, même quand ses couleurs s'en approchent."""
    m = ref["emask"]
    a = ref["egrad"][m]
    b = gp[m]
    a = a - a.mean()
    b = b - b.mean()
    den = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / den) if den > 1e-6 else 0.0


def _score(P, ref):
    fg = ref["fg"]
    if fg.sum() < 20:
        return 99.0
    d = np.abs(P - ref["rgb"]).mean(axis=2)[fg]
    s = float(np.percentile(d, 70))
    ring = ref["ring"]
    if ring.sum():
        c = float(np.abs(P[fg].mean(0) - P[ring].mean(0)).max())
        if c < 0.4 * min(ref["contrast"], 60):
            s += 40                                        # le « dessin » ne se voit pas
    return s


def _tiebreak_unused(P, a, b):
    """Deux icônes proches (Balloon Aura / Balloon Blessing) : on compare là où elles diffèrent."""
    ra, rb = a["rgb"], b["rgb"]
    m = (np.abs(ra - rb).max(axis=2) > 60) & a["fg"] | (np.abs(ra - rb).max(axis=2) > 60) & b["fg"]
    m[SIZE - TEXT_ROWS:, :] = False
    if m.sum() < 6:
        return a
    da = np.abs(P - ra).mean(axis=2)[m].mean()
    db = np.abs(P - rb).mean(axis=2)[m].mean()
    return a if da <= db else b


def _blessing(P):
    """Petit morceau de l'icône Balloon Blessing de Natro : lui reste juste sous Sober."""
    from .vision import find, template
    try:
        tpl = template("natro/statmonitor/buff_bitmaps__pBMBlessing")
    except Exception:  # noqa: BLE001
        return False
    return find(P.astype(np.int16), tpl, 21) is not None


def classify(P):
    """(clé, note, réf) de l'icône 38×38 `P`, ou (None, note, None). Note : écart des couleurs du
    dessin moins 40 × ressemblance des contours (plus bas = plus sûr)."""
    R = refs()
    if not R:
        return None, 99.0, None
    gp = _grad(P)
    scored = sorted((_score(P, r) - EDGE_WEIGHT * _edges(gp, r), k) for k, r in R.items())
    s, k = scored[0]
    best = R[k]
    if best["key"] in ("balloonaura", "blessing") or s > ACCEPT:
        if "blessing" in R and _blessing(P):
            return "blessing", min(s, 0.0), R["blessing"]
        if best["key"] == "blessing":
            best = R.get("balloonaura", best)
    if s > ACCEPT:
        return None, s, None
    return best["key"], s, best


def fill(P, ref):
    """Part du fond encore colorée (0 à 1), comptée depuis le bas : le temps restant du buff."""
    bg = ref.get("bg")
    if bg is None:
        # icône détourée (nectar) : le fond est la couleur la plus fréquente du bas de l'icône
        low = P[SIZE - 4:SIZE, :4].reshape(-1, 3)
        bg = np.median(low, axis=0)
    isbg = (np.abs(P - bg).max(axis=2) < 28) & ~ref["fg"]
    cols = np.concatenate([np.arange(0, 4), np.arange(SIZE - 4, SIZE)])
    rows = isbg[:, cols].mean(axis=1) > 0.5
    n = 0
    for y in range(SIZE - 1, -1, -1):
        if rows[y]:
            n = SIZE - y
        elif y < SIZE - TEXT_ROWS - 2 and n:
            if not rows[max(y - 1, 0)]:
                break
    return min(n / SIZE, 1.0)


# ---------------------------------------------------------------- nombres de piles
def _glyphs(white):
    """Taches blanches de la taille d'un caractère (8-connexes) ; les grandes taches (fond blanc de
    Haste, étoile de Bomb Combo…) et celles qui montent dans le dessin sont écartées."""
    H, W = white.shape
    seen = np.zeros_like(white)
    keep = np.zeros_like(white)
    for y0, x0 in zip(*np.nonzero(white)):
        if seen[y0, x0]:
            continue
        stack = [(y0, x0)]
        seen[y0, x0] = True
        pts = []
        while stack:
            y, x = stack.pop()
            pts.append((y, x))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < H and 0 <= xx < W and white[yy, xx] and not seen[yy, xx]:
                        seen[yy, xx] = True
                        stack.append((yy, xx))
        ys = [p[0] for p in pts]
        xs = [p[1] for p in pts]
        if max(ys) - min(ys) <= 13 and max(xs) - min(xs) <= 14 and min(ys) > 0 and len(pts) <= 90:
            for p in pts:
                keep[p] = True
    return keep


def _text(P, scale, thr=150):
    """Le nombre du bas de l'icône (blanc cerné de noir), en noir sur blanc et agrandi."""
    crop = P[SIZE - 17:SIZE]
    mn = crop.min(axis=2)
    mx = crop.max(axis=2)
    keep = _glyphs((mn >= 165) & (mx - mn <= 50))
    keep = _dilate(keep, 1) & (mx - mn <= 60)               # bords adoucis des caractères
    g = np.where(keep, mn, 0)
    im = Image.fromarray(g.clip(0, 255).astype(np.uint8)).resize((SIZE * scale, 17 * scale),
                                                                  Image.BICUBIC)
    return np.where(np.asarray(im) >= thr, 0, 255).astype(np.uint8)


def _tesseract(img, psm):
    buf = io.BytesIO()
    Image.fromarray(img).save(buf, "PNG")
    try:
        p = subprocess.run(["tesseract", "stdin", "stdout", "--psm", psm,
                            "-c", "tessedit_char_whitelist=x0123456789.",
                            "-c", "load_system_dawg=0", "-c", "load_freq_dawg=0", "tsv"],
                           input=buf.getvalue(), capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return []
    words = []
    for line in p.stdout.decode(errors="ignore").splitlines()[1:]:
        c = line.split("\t")
        if len(c) >= 12 and c[11].strip():
            words.append((int(c[6]), int(c[8]), c[11].strip(), int(c[7]), int(c[9])))
    return words


def read_numbers(patches, scale=6):
    """Textes « x36 », « x3.84 »… de plusieurs icônes, en un seul passage de tesseract : une icône
    par ligne (côte à côte, tesseract colle les nombres voisins)."""
    if not patches or shutil.which("tesseract") is None:
        return [""] * len(patches)
    h, pad = 17 * scale, 12 * scale
    step = h + pad
    canvas = np.full((len(patches) * step + pad, SIZE * scale + 2 * pad), 255, np.uint8)
    for i, P in enumerate(patches):
        y = pad + i * step
        canvas[y:y + h, pad:pad + SIZE * scale] = _text(P, scale)
    out = [""] * len(patches)
    for _x, _w, t, top, hh in _tesseract(canvas, "6"):
        k = int((top + hh / 2 - pad / 2) // step)
        if 0 <= k < len(out):
            out[k] += t
    return out


def read_number_alone(P, scale=8):
    if shutil.which("tesseract") is None:
        return ""
    a = _text(P, scale)
    pad = 8 * scale
    c = np.full((a.shape[0] + 2 * pad, a.shape[1] + 2 * pad), 255, np.uint8)
    c[pad:-pad, pad:-pad] = a
    return "".join(w[2] for w in _tesseract(c, "7"))


def parse(key, text):
    """Valeur d'une pile lue (« x36 » → 36, « x3.84 » → 3.84), ou None si elle n'a pas de sens."""
    t = text.replace("x", "").strip(".")
    if not t or not any(ch.isdigit() for ch in t):
        return None
    if key in DECIMAL:
        if "." not in t and len(t) == 3:
            t = t[0] + "." + t[1:]                       # « x384 » : le point n'a pas été vu
        if t.count(".") != 1 or len(t.split(".")[1]) != 2:
            return None
    elif "." in t:
        return None
    try:
        v = float(t)
    except ValueError:
        return None
    hi = MAX_STACK.get(key)
    if hi is not None and not (1 <= v <= hi):
        return None
    return v if key in DECIMAL else int(v)


# ---------------------------------------------------------------- lecture de la barre
def icons(frame, oy=0, numbers=True):
    """Icônes de la barre : liste de dict (key, kind, x, score, fill, value)."""
    if frame is None:
        return []
    f = np.asarray(frame)[..., :3].astype(np.float32)
    y = int(oy) + TOP
    H, W = f.shape[:2]
    if y < 0 or y + SIZE > H:
        return []
    found = []
    for k in range(min(W // SIZE, MAX_ICONS)):
        P = f[y:y + SIZE, k * SIZE:(k + 1) * SIZE]
        key, s, ref = classify(P)
        if key is None:
            continue
        found.append({"key": key, "kind": ref.get("kind", key), "x": k * SIZE, "score": round(s, 1),
                      "fill": round(fill(P, ref), 3), "value": None, "patch": P})
    if numbers:
        want = [i for i, ic in enumerate(found) if ic["key"] not in NO_NUMBER]
        texts = read_numbers([found[i]["patch"] for i in want])
        for i, t in zip(want, texts):
            ic = found[i]
            v = parse(ic["key"], t)
            if v is None and ic["key"] in DECIMAL:
                v = parse(ic["key"], read_number_alone(ic["patch"]))
            if v is None and ic["key"] == "bloat":
                v = round(ic["fill"] * 5 + 1, 2)          # comme Natro : x1 à x6 selon le fond
            if v is None and not t.replace("x", "").strip():
                v = 1                                     # pas de nombre écrit : une seule pile
            ic["value"] = v
            ic["text"] = t
    for ic in found:
        ic.pop("patch", None)
    return found


def detect(frame, oy=0):
    """Valeurs au format du StatMonitor (mêmes clés que statmon.detect de Natro)."""
    return to_stats(icons(frame, oy))


def save_debug(frame, oy, found, path):
    """Image de contrôle : la barre agrandie, chaque icône reconnue encadrée avec son nom."""
    from PIL import ImageDraw
    f = np.asarray(frame)[..., :3]
    y = int(oy) + TOP
    W = min(f.shape[1], MAX_ICONS * SIZE)
    strip = Image.fromarray(f[max(y - 2, 0):y + SIZE + 2, :W].astype(np.uint8)).resize((W * 2, (SIZE + 4) * 2))
    out = Image.new("RGB", (W * 2, (SIZE + 4) * 2 + 28), (20, 20, 20))
    out.paste(strip, (0, 0))
    d = ImageDraw.Draw(out)
    for ic in found:
        x = ic["x"] * 2
        d.rectangle((x, 2, x + SIZE * 2 - 1, (SIZE + 3) * 2), outline=(0, 255, 0), width=2)
        label = ic["kind"] + ("" if ic["value"] in (None, 1) else f" {ic['value']}")
        d.text((x + 2, (SIZE + 4) * 2 + 4), label[:16], fill=(255, 255, 255))
    out.save(path)


def to_stats(found):
    """Icônes lues → valeurs du StatMonitor."""
    from .statmon import ALL_BUFFS
    v = {b: 0 for b in ALL_BUFFS}
    for ic in found:
        key, kind, val = ic["key"], ic["kind"], ic["value"]
        if key == "boost":
            v[kind] = max(v.get(kind, 0), val or 1)
        elif key in NECTARS:
            v[key] = max(v[key], round(ic["fill"] * 100))
        elif key in NO_NUMBER:
            v[key] = 1
        elif val is not None:
            v[key] = max(v.get(key, 0), val)
        else:
            v[key] = max(v.get(key, 0), 1)
    return v


# ---------------------------------------------------------------- Haste, en rapide (marche)
DIGIT_ROWS = (21, 38)                     # lignes de l'icône où s'écrit le nombre
DIGIT_X = 22                              # le dernier chiffre est toujours collé à droite
_digits = None


def _digit_refs():
    """Les dix chiffres tels que Roblox les dessine (ui/buffs/stack_digits.png, pris sur de vraies
    captures), chacun avec les pixels qui comptent : le blanc et son contour noir."""
    global _digits
    if _digits is None:
        import os
        a = np.asarray(Image.open(os.path.join(_UI_BUFFS, "stack_digits.png")).convert("RGBA")).astype(np.float32)
        _digits = [(a[:, d * 16:(d + 1) * 16, 0], a[:, d * 16:(d + 1) * 16, 3] > 128) for d in range(10)]
    return _digits


def stack_count(P):
    """Nombre de piles « x2 »…« x10 » écrit en bas à droite d'une icône (38 × 38), en environ 1 ms.
    1 : pas de nombre. None : il y a quelque chose mais on ne sait pas le lire.
    On cherchait les chiffres de Natro au pixel exact ; depuis mi-décembre 2026 Roblox adoucit les
    bords autrement, plus aucun ne collait et Haste x7 comptait pour x1 : on compare maintenant des
    formes, avec de la marge."""
    a = np.asarray(P)[DIGIT_ROWS[0]:DIGIT_ROWS[1], :, :3].astype(np.float32).min(axis=2)
    h, w = a.shape
    if w < SIZE or h < DIGIT_ROWS[1] - DIGIT_ROWS[0]:
        a = np.pad(a, ((0, max(0, DIGIT_ROWS[1] - DIGIT_ROWS[0] - h)), (0, max(0, SIZE - w))), mode="edge")
    pad = np.pad(a, 3, mode="edge")
    best, digit = 99.0, None
    for d, (ref, mask) in enumerate(_digit_refs()):
        ys, xs = np.nonzero(mask)
        want = ref[ys, xs]
        for dy in (-1, 0, 1):
            for dx in (-2, -1, 0, 1, 2):
                got = pad[ys + 3 + dy, xs + 3 + dx + DIGIT_X]
                s = float(np.abs(got - want).mean())
                if s < best:
                    best, digit = s, d
    if best <= 45 and digit != 1:
        return digit or 10                                  # le 0 vient de « x10 »
    # pas de nombre : le fond clair de l'icône, sans contour noir
    return 1 if (a[1:15, DIGIT_X + 2:] <= 70).sum() < 12 else None


def haste(frame, oy=0):
    """Piles de Haste (0 = pas de Haste) pour la vitesse de marche, en quelques ms : retrouve le
    bonhomme qui court même quand le fond gris clair de l'icône s'est vidé (fin du buff), là où
    movespeed.haste_sober ne voit plus rien. Renvoie (piles, coconut haste) ; piles = None quand la
    Haste est là mais que son nombre est illisible (voir stack_count)."""
    if frame is None:
        return 0, False
    R = refs()
    if "haste" not in R or "melody" not in R:
        return 0, False
    f = np.asarray(frame)
    y = int(oy) + TOP
    if y < 0 or y + SIZE > f.shape[0]:
        return 0, False
    band = f[y:y + SIZE - TEXT_ROWS, :min(f.shape[1], MAX_ICONS * SIZE), :3].astype(np.int16)
    # tri rapide : le bonhomme est gris (un peu teinté parfois, ex. rosé), de 90 à 180
    mx = band.max(axis=2)
    mn = band.min(axis=2)
    grey = (mx - mn <= 24) & (mn >= 90) & (mx <= 185)
    per_slot = grey.sum(axis=0)
    n = band.shape[1] // SIZE
    counts = per_slot[:n * SIZE].reshape(n, SIZE).sum(axis=1)
    found = []
    for k in np.nonzero(counts >= 40)[0]:
        P = f[y:y + SIZE, k * SIZE:(k + 1) * SIZE, :3].astype(np.float32)
        gp = _grad(P)
        sh = _score(P, R["haste"]) - EDGE_WEIGHT * _edges(gp, R["haste"])
        sm = _score(P, R["melody"]) - EDGE_WEIGHT * _edges(gp, R["melody"])
        if sh <= ACCEPT and sh < sm:
            found.append(int(k))
    if not found:
        return 0, False
    return stack_count(f[y:y + SIZE, found[0] * SIZE:(found[0] + 1) * SIZE, :3]), len(found) >= 2
