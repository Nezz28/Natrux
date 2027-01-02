"""StatMonitor de Natro (submacros/StatMonitor.ahk, par SP) : détection des buffs toutes les 6 s
et rapport horaire en image, avec la même mise en page (image 6000 × 5800 de Natro, dessinée
ici au tiers), les mêmes sections, couleurs et icônes."""
import io
import os
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .machines import img
from .report import duration
from .vision import _natro_image, find

S = 1 / 3                                   # 6000 × 5800 → 2000 × 1933
W0, H0 = 6000, 5800
FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui", "fonts")

LINE_BUFFS = ["focus", "bombcombo", "balloonaura", "clock", "honeymark", "pollenmark", "reindeerfetch"]
ONOFF = ["jbshare", "babylove", "festivemark", "guiding"]
BEARS = ["Brown", "Black", "Panda", "Polar", "Gummy", "Science", "Mother"]
NECTARS = ["comforting", "motivating", "satisfying", "refreshing", "invigorating"]
ALL_BUFFS = (["haste", "melody", "redboost", "blueboost", "whiteboost", "bear", "mondo", "blessing", "inspire",
              "bloat", "tideblessing", "tidepower", "popstar"] + LINE_BUFFS + ONOFF + NECTARS)


# ====================================================================== détection
def _tpl(name):
    return img("statmonitor/" + name)


def _search(area, name, x1=0, y1=0, x2=None, y2=None, var=0):
    """Gdip_ImageSearch dans [x1, x2) × [y1, y2) de la bande des buffs : 1re correspondance la plus à gauche."""
    H, W = area.shape[:2]
    x2 = W if x2 is None else min(int(x2), W)
    y2 = H if y2 is None else min(int(y2), H)
    x1, y1 = max(int(x1), 0), max(int(y1), 0)
    if x2 <= x1 or y2 <= y1:
        return None
    try:
        tpl = _tpl(name)
    except (KeyError, OSError):
        return None
    sub = area[y1:y2, x1:x2]
    best = None
    hay = sub.copy()
    for _ in range(6):
        pos = find(hay, tpl, var)
        if pos is None:
            break
        if best is None or pos[0] < best[0]:
            best = pos
        hay[pos[1]:pos[1] + tpl.h, pos[0]:pos[0] + tpl.w] = -999
    return None if best is None else (x1 + best[0], y1 + best[1])


def _stack(area, x1, y1, x2, y2):
    """Chiffre de pile (x1 à x10) à côté d'une icône : buff_characters de Natro."""
    for k in range(1, 10):
        n = 10 - k
        if _search(area, f"buff_characters__{n}", x1, y1, x2, y2) is not None:
            return 10 if k == 9 else n
    return 1


def detect(area):
    """DetectBuffs : `area` = bande de 50 px sous la barre du haut (offsetY + 30)."""
    v = {}
    for b in ONOFF:
        name = {"jbshare": "JBShare", "babylove": "BabyLove", "festivemark": "FestiveMark", "guiding": "Guiding"}[b]
        var = 6 if "mark" in b else 10 if b == "guiding" else 0
        v[b] = int(_search(area, f"buff_bitmaps__pBM{name}", 0, 30, var=var) is not None)
    v["bear"] = int(any(_search(area, f"buff_bitmaps__pBMBear{bear}", 0, 43, None, 45, 8) is not None
                        for bear in BEARS))
    names = {"focus": "Focus", "bombcombo": "BombCombo", "balloonaura": "BalloonAura", "clock": "Clock",
             "honeymark": "HoneyMark", "pollenmark": "PollenMark", "reindeerfetch": "ReindeerFetch"}
    for b in LINE_BUFFS:
        pos = _search(area, f"buff_bitmaps__pBM{names[b]}", 0, 20 if "mark" in b else 30, None, 50,
                      6 if "mark" in b else 0)
        v[b] = 0 if pos is None else _stack(area, pos[0] - 20, 15, pos[0], 50)
    pos = _search(area, "buff_bitmaps__pBMMondo", 0, 20, None, 46, 21)
    v["mondo"] = 0 if pos is None else _stack(area, pos[0] + 16, 20, pos[0] + 36, 46)
    v["haste"] = v["melody"] = 0
    x = 0
    for _ in range(3):                                  # mélodie, haste, coconut haste
        pos = _search(area, "buff_bitmaps__pBMHaste", x, 30)
        if pos is None:
            break
        x = pos[0]
        if _search(area, "buff_bitmaps__pBMMelody", x + 2, 15, x + 34, 40, 12) is not None:
            v["melody"] = 1
        elif not v["haste"]:
            v["haste"] = _stack(area, x + 6, 15, x + 44, 50)
        x += 44
    for c in ("redboost", "blueboost", "whiteboost"):
        v[c] = 0
    x2 = area.shape[1]
    for _ in range(3):
        pos = _search(area, "buff_bitmaps__pBMBoost", 0, 30, x2)
        if pos is None:
            break
        x, y = pos
        strip = area[15:34, max(x - 30, 0):max(x - 4, 0), :3]
        red = np.all(np.abs(strip - np.array([0xe4, 0x61, 0x56])) <= 20, axis=2).sum(axis=0)
        blue = np.all(np.abs(strip - np.array([0x56, 0xa4, 0xe4])) <= 20, axis=2).sum(axis=0)
        kind = "redboost" if (red >= 2).any() else "blueboost" if (blue >= 2).any() else "whiteboost"
        v[kind] = _stack(area, x - 20, 15, x, 50)
        x2 = x - (2 * y - 53)
        if x2 <= 0:
            break
    for b in ("blessing", "inspire"):
        if b == "blessing" and _search(area, "buff_bitmaps__pBMBlessingx100", 0, 20, var=21) is not None:
            v[b] = 100
            continue
        pos = _search(area, f"buff_bitmaps__pBM{b.capitalize()}", 0, 20, var=21 if b == "blessing" else 0)
        if pos is None:
            v[b] = 0
            continue
        x = pos[0]
        lo, hi = (x + 8, x + 36) if b == "blessing" else (x - 20, x)
        digits = {}
        for n in range(10):
            try:
                tpl = _tpl(f"buff_characters__{n}")
            except (KeyError, OSError):
                continue
            hay = area[15:50, max(lo, 0):max(hi, 0)].copy()
            for _ in range(5):
                p = find(hay, tpl, 1)
                if p is None:
                    break
                digits.setdefault(p[0], n)
                hay[p[1]:p[1] + tpl.h, p[0]:p[0] + tpl.w] = -999
        num = "".join(str(digits[k]) for k in sorted(digits))
        v[b] = min(int(num), 50 if b == "inspire" else 100) if num else 1
    for b in ["bloat"] + NECTARS:
        name = f"buff_bitmaps__pBM{b.capitalize()}"
        pos = _search(area, name, 0, 30, var=0)
        if pos is None:
            v[b] = 0
            continue
        p2 = _search(area, name, pos[0], 6, pos[0] + 38, 44)
        if p2 is None:
            v[b] = 0
            continue
        f = min((44 - p2[1]) / 38, 1)
        v[b] = round(f * 5 + 1, 2) if b == "bloat" else round(f * 100)
    v["tideblessing"] = 0
    pos = _search(area, "buff_bitmaps__pBMTideBlessing", 0, 30)
    if pos is not None:
        x = pos[0]
        col = area[6:44, max(x - 16, 0):x + 36, :3]
        hit = np.all(np.abs(col - np.array([0x91, 0xc2, 0xfd])) <= 0, axis=2)
        ys = np.nonzero(hit.any(axis=1))[0]
        if len(ys):
            v["tideblessing"] = round(1.01 + 0.19 * (44.3 - (6 + ys[0])) / 38, 2)
    v["popstar"] = 0
    return v


# ====================================================================== dessin
_fonts = {}


def font(size):
    size = max(int(size * S), 6)
    if size not in _fonts:
        for name in ("Geist-Bold.ttf", "DejaVuSans-Bold.ttf"):
            try:
                path = os.path.join(FONT_DIR, name) if name.startswith("Geist") else name
                _fonts[size] = ImageFont.truetype(path, size)
                break
            except OSError:
                continue
        else:
            _fonts[size] = ImageFont.load_default()
    return _fonts[size]


def P(*v):
    return [x * S for x in v]


def rgba(c, a=None):
    """0xAARRGGBB → (r, g, b, a)."""
    al = (c >> 24) & 255 if a is None else a
    return ((c >> 16) & 255, (c >> 8) & 255, c & 255, al)


def text(d, s, x, y, size, color=0xffffffff, align="l", width=None):
    """Gdip_TextToGraphics : x / y = coin haut-gauche, Center / Right dans `width` si donnée."""
    f = font(size)
    if align == "c" and width is not None:
        x = x + width / 2
    if align == "r" and width is not None:
        x = x + width
    anchor = {"l": "la", "c": "ma", "r": "ra"}[align]
    d.text((x * S, y * S), str(s), font=f, fill=rgba(color), anchor=anchor)
    return d.textlength(str(s), font=f) / S


def rrect(d, box, r, fill=None, outline=None, width=0):
    x, y, w, h = box
    d.rounded_rectangle(P(x, y, x + w, y + h), radius=r * S, fill=fill and rgba(fill),
                        outline=outline and rgba(outline), width=max(int(width * S), 1) if outline else 0)


def icon(name, size):
    try:
        im = _natro_image("statmonitor/" + name).convert("RGBA")
    except (KeyError, OSError):
        return None
    return im.resize((max(int(size * S), 1),) * 2, Image.LANCZOS)


def _ui_icon(name, size):
    """Icône de buff prise sur une vraie capture (ui/buffs/<name>.png), sans le nombre du bas."""
    import os
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui", "buffs", name + ".png")
    try:
        im = Image.open(path).convert("RGBA")
    except OSError:
        return None
    w, h = im.size
    bg = im.getpixel((2, 2))
    im = im.copy()
    ImageDraw.Draw(im).rectangle((0, int(h * 0.62), w, h), fill=bg)      # efface « x163 »
    return im.resize((max(int(size * S), 1),) * 2, Image.LANCZOS)


def fmt_number(n):
    """FormatNumber de StatMonitor : 54.22T, 742.2B…"""
    if n is None:                  # compteur jamais lu : « 0 » faisait croire à une heure sans miel
        return "N/A"
    n = float(n)
    for div, suf in ((1e15, "Q"), (1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(n) >= div:
            v = n / div
            return f"{v:.3g}{suf}" if v < 100 else f"{v:.4g}{suf}"
    return f"{n:.0f}"


def fmt_axis(values):
    """Graduations d'un axe : assez de décimales pour qu'elles soient toutes différentes (un gain
    de 41B sur 55T donnait cinq fois « 55.5T »)."""
    top = max((abs(float(v)) for v in values), default=0)
    div, suf = next(((d, s) for d, s in ((1e15, "Q"), (1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K"))
                     if top >= d), (1, ""))
    for dec in range(0, 5):
        out = [f"{float(v) / div:.{dec}f}{suf}" for v in values]
        if len(set(out)) == len(out):
            return out
    return out


REGIONS = {"honey/sec": (120, 120, 4080, 1080), "stats": (W0 - 1560 - 120, 120, 1560, H0 - 240),
           "backpack": (120, 240 + 1080, 4080, 678), "buffs": (120, 360 + 1758, 4080, H0 - 480 - 1758)}
_st = REGIONS["stats"]
STAT = {"lasthour": (_st[0] + 100, _st[1] + 100, _st[2] - 200, 1206),
        "session": (_st[0] + 100, _st[1] + 1406, _st[2] - 200, 1289),
        "buffs": (_st[0] + 100, _st[1] + 2795, _st[2] - 200, 720),
        "planters": (_st[0] + 100, _st[1] + 3615, _st[2] - 200, 495),
        "stats": (_st[0] + 100, _st[1] + 4220, _st[2] - 200, 620),
        "info": (_st[0] + 100, _st[1] + 4940, _st[2] - 200, _st[3] - 4940 - 100)}
_hs, _bp, _bf = REGIONS["honey/sec"], REGIONS["backpack"], REGIONS["buffs"]
GRAPHS = {"honey/sec": (_hs[0] + 320, _hs[1] + 130, 3600, 800),
          "backpack": (_bp[0] + 320, _bp[1] + 130, 3600, 400)}
for _i, _k in enumerate(["boost", "haste", "focus", "bombcombo", "balloonaura", "inspire", "reindeerfetch"]):
    GRAPHS[_k] = (_bf[0] + 320, _bf[1] + 135 + 300 * _i, 3600, 280)
for _i, _k in enumerate(["honeymark", "pollenmark", "festivemark"]):
    GRAPHS[_k] = (_bf[0] + 320, _bf[1] + 2235 + 140 * _i, 3600, 120)
for _i, _k in enumerate(["popstar", "melody", "bear", "babylove", "jbshare", "guiding"]):
    GRAPHS[_k] = (_bf[0] + 320, _bf[1] + 2655 + 130 * _i, 3600, 110)
GRAPHS["honey"] = (STAT["lasthour"][0] + 200, STAT["lasthour"][1] + 650, 1080, 480)
GRAPHS["honey12h"] = (STAT["session"][0] + 200, STAT["session"][1] + 734, 1080, 480)
COLORS = {"gather": 0xffa6ff7c, "convert": 0xfffeca40, "other": 0xff859aad}
BUFF_COLORS = {"focus": 0xff22ff06, "haste": 0xfff0f0f0, "bombcombo": 0xffa0a0a0, "balloonaura": 0xff3350c3,
               "inspire": 0xfff4ef14, "reindeerfetch": 0xffcc2c2c, "honeymark": 0xffffd119,
               "pollenmark": 0xffffe994, "festivemark": 0xffc84335, "popstar": 0xff0096ff,
               "melody": 0xfff0f0f0, "bear": 0xffb26f3e, "babylove": 0xff8de4f3, "jbshare": 0xfff9ccff,
               "guiding": 0xffffef8e}
NECTAR_COLORS = {"comforting": 0xff7e9eb3, "motivating": 0xff937db3, "satisfying": 0xffb398a7,
                 "refreshing": 0xff78b375, "invigorating": 0xffb35951}


def _poly(layer, pts, color, width=6, fill_alpha=0x7f):
    dd = ImageDraw.Draw(layer)
    if len(pts) >= 3:
        dd.polygon([(x * S, y * S) for x, y in pts], fill=rgba(color, fill_alpha))
    line = [(x * S, y * S) for x, y in pts[1:-1]]
    if len(line) >= 2:
        dd.line(line, fill=rgba(color), width=max(int(width * S), 1))


def render(stats, a=None, b=None, version="", honey_source="", planters=None):
    b = b or time.time()
    a = a or b - 3600
    Wd, Hd = int(W0 * S), int(H0 * S)
    im = Image.new("RGBA", (Wd, Hd), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, Wd - 1, Hd - 1), radius=60 * S, fill=rgba(0xff121212))
    for box in REGIONS.values():
        rrect(d, box, 20, 0xff201e20, 0xff282628, 10)
    for box in STAT.values():
        rrect(d, box, 20, 0xff2c2a2c, 0xff353335, 10)
    for k, t in (("honey/sec", "HONEY/SEC"), ("buffs", "BUFF UPTIME"), ("backpack", "BACKPACK")):
        x, y, w, _ = REGIONS[k]
        text(d, t, x, y + 16, 64, align="c", width=w)

    grid = rgba(0x40c0c0f0)
    pw = max(int(4 * S), 1)
    for i in range(61):
        n = 45 if i % 10 == 0 else 25
        for k in ("honey/sec", "backpack"):
            gx, gy, gw, gh = GRAPHS[k]
            x = gx + gw * i // 60
            d.line(P(x, gy + gh + 20, x, gy + gh + 20 + n), fill=grid, width=pw)
        gx = GRAPHS["boost"][0] + GRAPHS["boost"][2] * i // 60
        yb = _bf[1] + _bf[3] - 125
        d.line(P(gx, yb, gx, yb + n), fill=grid, width=pw)
        if i % 10 == 0:
            for gx_, gy_, gw_, gh_ in GRAPHS.values():
                x = gx_ + gw_ * i // 60
                d.line(P(x, gy_, x, gy_ + gh_), fill=grid, width=pw)
        if 1 <= i <= 3:
            y = _hs[1] + 130 + (_hs[3] - 280) * i // 4
            d.line(P(_hs[0] + 260, y, _hs[0] + _hs[2] - 100, y), fill=grid, width=pw)
    for k, (gx, gy, gw, gh) in GRAPHS.items():
        if gh in (280, 400):
            d.line(P(gx - 60, gy + gh // 2, gx + gw + 60, gy + gh // 2), fill=grid, width=pw)
        elif gh == 480:
            for j in range(1, 4):
                d.line(P(gx - 60, gy + gh * j // 4, gx + gw + 60, gy + gh * j // 4), fill=grid, width=pw)
    shade = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for k, (gx, gy, gw, gh) in GRAPHS.items():
        sd.rectangle(P(gx - 60, gy, gx + gw + 60, gy + gh), fill=rgba(0x80141414))
    im.alpha_composite(shade)
    d = ImageDraw.Draw(im)
    for k, (gx, gy, gw, gh) in GRAPHS.items():
        if k in ("honey/sec", "backpack", "honey", "honey12h"):
            continue
        ic = icon(f"pBM{k}", 110)
        if ic:
            im.alpha_composite(ic, (int((_bf[0] + 75) * S), int((gy + gh // 2 - 55) * S)))
        d.line(P(gx - 60, gy + gh + 10, gx + gw + 60, gy + gh + 10), fill=grid, width=pw)

    # heures sous les graphiques
    times = [time.strftime("%H:%M", time.localtime(a + 600 * i)) for i in range(7)]
    for k in ("honey/sec", "backpack", "buffs"):
        x, y, w, h = REGIONS[k]
        for i, t in enumerate(times):
            text(d, t, x + 320 + (w - 480) * i // 6, y + h - 85, 44, align="c", width=0)

    span = max(b - a, 1)
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))

    def tx(gx, gw, t):
        return gx + gw * (t - a) / span

    # --- miel / s, coloré par activité
    pts = [(t, v) for t, v in stats.honey if t <= b]
    rate = []
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t1 > a and t1 > t0:
            rate.append((max(t0, a), t1, max(v1 - v0, 0) / (t1 - t0)))
    gx, gy, gw, gh = GRAPHS["honey/sec"]
    top = max([r for *_, r in rate] + [1000])
    for i in range(5):
        text(d, fmt_number(top - top * i / 4), gx - 320, gy + gh * i // 4 - 28, 40, align="r", width=240)
    acts = stats.activity + [(b, None)]
    for (s0, kind), (s1, _) in zip(acts, acts[1:]):
        lo, hi = max(s0, a), min(s1, b)
        if hi <= lo or kind is None:
            continue
        seg = [(max(t0, lo), min(t1, hi), r) for t0, t1, r in rate if t1 > lo and t0 < hi]
        if not seg:
            continue
        poly = [(tx(gx, gw, seg[0][0]), gy + gh)]
        for t0, t1, r in seg:
            y = gy + gh - gh * r / top
            poly += [(tx(gx, gw, t0), y), (tx(gx, gw, t1), y)]
        poly.append((tx(gx, gw, seg[-1][1]), gy + gh))
        _poly(layer, poly, COLORS[kind])

    # --- sac (dégradé rouge → orange → vert)
    gx, gy, gw, gh = GRAPHS["backpack"]
    for i in range(3):
        text(d, f"{100 - 50 * i}%", gx - 320, gy + gh * i // 2 - 28, 40, align="r", width=240)
    bag = [(t, v) for t, v in stats.bag if a <= t <= b]
    if len(bag) >= 2:
        grad = Image.new("RGBA", (max(int(gw * S), 1), max(int(gh * S), 1)))
        gd = ImageDraw.Draw(grad)
        H_ = grad.height
        for yy in range(H_):
            f = yy / max(H_ - 1, 1)
            c = (0xff, 0x00, 0x00) if f < 0.2 else (0xff, int(0x80 * (f - 0.2) / 0.6 + 0x00), 0) if f < 0.8 \
                else (0x41, 0xff, 0x80)
            if 0.2 <= f < 0.8:
                t_ = (f - 0.2) / 0.6
                c = (int(0xff + (0x41 - 0xff) * t_), int(0x80 + (0xff - 0x80) * t_), int(0x80 * t_))
            gd.line((0, yy, grad.width, yy), fill=c + (255,))
        mask = Image.new("L", grad.size, 0)
        md = ImageDraw.Draw(mask)
        poly = [(0, H_)] + [((gw * (t - a) / span) * S, (gh - gh * v / 100) * S) for t, v in bag] + \
               [((gw * (bag[-1][0] - a) / span) * S, H_)]
        md.polygon(poly, fill=128)
        md.line(poly[1:-1], fill=255, width=max(int(6 * S), 1))
        grad.putalpha(mask)
        layer.alpha_composite(grad, (int(gx * S), int(gy * S)))

    # --- buffs
    sb = [(t, v) for t, v in getattr(stats, "sbuffs", []) if a <= t <= b]

    def series(key):
        return [(t, v.get(key, 0) or 0) for t, v in sb]

    def gather_avg(key):
        vals = [v.get(key, 0) or 0 for t, v in sb if _act_at(stats, t) == "gather"]
        return sum(vals) / len(vals) if vals else 0.0

    for k in ("boost", "haste", "focus", "bombcombo", "balloonaura", "inspire", "reindeerfetch"):
        gx, gy, gw, gh = GRAPHS[k]
        keys = ["whiteboost", "redboost", "blueboost"] if k == "boost" else [k]
        mx = max(((max(v for _, v in series(k)) if sb else 0) + 4) // 5 * 5, 5) if k == "inspire" else 10
        text(d, f"x0-{mx}", gx - 190, gy + 190, 44, align="c", width=0)
        for j, key in enumerate(keys):
            color = {"whiteboost": 0xffffffff, "redboost": 0xffe46156, "blueboost": 0xff56a4e4}.get(
                key, BUFF_COLORS.get(key, 0xffffffff))
            yy = gy + (72 - 36 * (j + 1)) if k == "boost" else gy + 36
            text(d, f"x{gather_avg(key):.3f}", gx - 190, yy, 32, color, align="c", width=0)
            ser = series(key)
            if len(ser) >= 2:
                poly = [(tx(gx, gw, ser[0][0]), gy + gh)] + \
                       [(tx(gx, gw, t), gy + gh - min(v, mx) / mx * gh) for t, v in ser] + \
                       [(tx(gx, gw, ser[-1][0]), gy + gh)]
                _poly(layer, poly, color, 4, 0x50)
    for k in ("honeymark", "pollenmark"):
        gx, gy, gw, gh = GRAPHS[k]
        ld = ImageDraw.Draw(layer)
        for t, v in series(k):
            if 0 < v < 4:
                x = tx(gx, gw, t)
                ld.rectangle(P(x, gy + gh * (3 - v) // 3, x + 6, gy + gh), fill=rgba(BUFF_COLORS[k], 0x9f))
    for k in ("festivemark", "popstar", "melody", "bear", "babylove", "jbshare", "guiding"):
        gx, gy, gw, gh = GRAPHS[k]
        ld = ImageDraw.Draw(layer)
        ser = series(k)
        for (t, v), nxt in zip(ser, ser[1:] + [(min(b, ser[-1][0] + 6) if ser else b, 0)]):
            if v:
                ld.rectangle(P(tx(gx, gw, t), gy, tx(gx, gw, nxt[0]), gy + gh), fill=rgba(BUFF_COLORS[k], 0x9f))

    # --- courbes du miel (dernière heure, 12 h)
    for k, a2, color in (("honey", a, None), ("honey12h", max(stats.start, b - 12 * 3600), 0xff0e8bf0)):
        gx, gy, gw, gh = GRAPHS[k]
        pts = [(t, v) for t, v in stats.honey if a2 <= t <= b]
        lo = min([v for _, v in pts] or [0])
        hi = max([v for _, v in pts] or [1000])
        hi = max(hi, lo + 1000)
        axis = fmt_axis([hi - (hi - lo) * i / 4 for i in range(5)])
        for i in range(5):
            text(d, axis[i], gx - 310, gy + gh * i // 4 - 20, 28, align="r", width=240)
        labels = [time.strftime("%H:%M", time.localtime(a2 + (b - a2) * i / 6)) for i in range(7)]
        for i, t in enumerate(labels):
            text(d, t, gx + gw * i // 6, gy + gh + 14, 30, align="c", width=0)
        if len(pts) >= 2:
            def X(t):
                return gx + gw * (t - a2) / max(b - a2, 1)

            def Y(v):
                return gy + gh - gh * (v - lo) / (hi - lo)
            if color is None:
                for (s0, kind), (s1, _) in zip(acts, acts[1:]):
                    lo_t, hi_t = max(s0, a2), min(s1, b)
                    seg = [(t, v) for t, v in pts if lo_t <= t <= hi_t]
                    if kind and len(seg) >= 2:
                        _poly(layer, [(X(seg[0][0]), gy + gh)] + [(X(t), Y(v)) for t, v in seg] +
                              [(X(seg[-1][0]), gy + gh)], COLORS[kind])
            else:
                _poly(layer, [(X(pts[0][0]), gy + gh)] + [(X(t), Y(v)) for t, v in pts] +
                      [(X(pts[-1][0]), gy + gh)], color)
    im.alpha_composite(layer)
    d = ImageDraw.Draw(im)

    # --- dernière heure
    sx, sy, sw, _ = STAT["lasthour"]
    text(d, "LAST HOUR", sx, sy + 4, 64, align="c", width=sw)
    earned = stats.earned_between(a, b)
    sess = max(b - stats.start, 1)
    gained = stats.gained
    avg = gained / sess * 3600 if gained is not None and sess >= 300 else earned
    text(d, "Honey Earned", sx, sy + 96, 60, 0xcfffffff, align="r", width=sw // 2 - 40)
    w = text(d, fmt_number(earned), sx + sw // 2 + 40, sy + 96, 60)
    if avg and earned is not None:
        x = sx + sw // 2 + 40 + w + 10
        up = earned >= avg
        tri = [(x + 45, sy + 119), (x + 20, sy + 161), (x + 70, sy + 161)] if up else \
            [(x + 20, sy + 119), (x + 70, sy + 119), (x + 45, sy + 161)]
        d.polygon([(px * S, py * S) for px, py in tri], fill=rgba(0xff00ff00 if up else 0xffff0000))
    text(d, "Hourly Average", sx, sy + 180, 60, 0xcfffffff, align="r", width=sw // 2 - 40)
    w = text(d, fmt_number(avg), sx + sw // 2 + 40, sy + 180, 60)
    if avg and earned is not None:
        ch = (earned - avg) / avg * 100
        text(d, f"({ch:+.0f}%)", sx + sw // 2 + 40 + w + 20, sy + 180, 60,
             0xffff0000 if ch < 0 else 0xff888888 if round(ch) == 0 else 0xff00ff00)
    _pie(d, stats.activity_time(a, b), sx, sy, sw, 318, 348, 335)

    # --- session
    sx, sy, sw, _ = STAT["session"]
    text(d, "SESSION", sx, sy + 4, 64, align="c", width=sw)
    for i, (k, v) in enumerate((("Current Honey", fmt_number(stats.honey[-1][1] if stats.honey else None)),
                                ("Session Honey", fmt_number(gained)), ("Session Time", hms(sess)))):
        text(d, k, sx, sy + 96 + 84 * i, 60, 0xcfffffff, align="r", width=sw // 2 - 40)
        text(d, v, sx + sw // 2 + 40, sy + 96 + 84 * i, 60)
    _pie(d, stats.activity_time(stats.start, b), sx, sy, sw, 402, 432, 419)

    # --- buffs (horloge, bénédiction, bloat, marée, mondo) et nectars
    sx, sy, sw, _ = STAT["buffs"]
    text(d, "BUFFS", sx, sy + 4, 64, align="c", width=sw)
    last = sb[-1][1] if sb else {}
    # + Tide Power (piles du Tide Popper), que le Stat Monitor de Natro n'affiche pas
    box_keys = ["clock", "blessing", "bloat", "tideblessing", "tidepower", "mondo"]
    isz = 190
    for i, k in enumerate(box_keys):
        x = sx + 48 + i * (sw - 96 - isz) / (len(box_keys) - 1)
        ic = icon(f"pBM{k}", isz) if k != "tidepower" else _ui_icon("tidepower", isz)
        if ic:
            im.alpha_composite(ic, (int(x * S), int((sy + 139) * S)))
        d = ImageDraw.Draw(im)
        val = last.get(k, 0)
        if not val:
            shade = Image.new("RGBA", im.size, (0, 0, 0, 0))
            ImageDraw.Draw(shade).rectangle(P(x - 1, sy + 138, x + isz, sy + 139 + isz), fill=(0, 0, 0, 0x70))
            im.alpha_composite(shade)
            d = ImageDraw.Draw(im)
        f = font(64)
        d.text(((x + isz / 2) * S, (sy + 139 + isz - 40) * S), f"x{val}", font=f, fill=(255, 255, 255, 255),
               anchor="mm", stroke_width=max(int(5 * S), 1), stroke_fill=(0, 0, 0, 255))
    for i, k in enumerate(NECTARS):
        x = sx + 50 + i * (sw - 100 - 200) / 4
        val = int(last.get(k, 0) or 0)
        color = NECTAR_COLORS[k]
        box = P(x, sy + 410, x + 200, sy + 610)
        d.arc(box, -90, 270, fill=rgba(color, 0x30), width=max(int(32 * S), 1))
        if val:
            d.arc(box, -90, -90 + val / 100 * 360, fill=rgba(color), width=max(int(32 * S), 1))
        text(d, f"{val}%", x, sy + 472, 54, color, align="c", width=200)
        text(d, k[:3].upper(), x, sy + 630, 48, color, align="c", width=200)

    # --- planteurs
    sx, sy, sw, _ = STAT["planters"]
    text(d, "PLANTERS", sx, sy + 4, 64, align="c", width=sw)
    planters = (planters or [])[:3] + [None] * (3 - len(planters or []))
    for i, p in enumerate(planters):
        x = sx + sw // 2 - (110 + 220 * 2) + i * 440
        name = (p or {}).get("planter", "Unknown")
        ic = icon(f"pBM{name.replace(' ', '')}", 220) or icon("pBMUnknown", 220)
        if ic:
            im.alpha_composite(ic, (int(x * S), int((sy + 110) * S)))
        d = ImageDraw.Draw(im)
        text(d, (p or {}).get("field", "None"), x + 110 - 36, sy + 340, 52, align="c", width=72)
        left = (p or {}).get("ready_at")
        t = "N/A" if not left else ("Ready" if left <= b else duration(left - b))
        text(d, t, x + 130, sy + 406, 46, 0xcfffffff, align="c", width=0)

    # --- stats
    sx, sy, sw, _ = STAT["stats"]
    text(d, "STATS", sx, sy + 4, 64, align="c", width=sw)
    rows = [("Total Boss Kills", stats.boss_kills), ("Total Vic Kills", stats.vic_kills),
            ("Total Bug Kills", getattr(stats, "bug_kills", 0)), ("Total Planters", stats.planters),
            ("Quests Done", stats.quests), ("Disconnects", stats.disconnects)]
    for i, (k, v) in enumerate(rows):
        y = sy + 96 + 84 * i
        text(d, k, sx, y, 60, 0xcfffffff, align="r", width=sw // 2 - 40)
        text(d, str(v), sx + sw // 2 + 40, y, 60)
        rrect(d, (sx + sw // 2 + 260, y + 36, 50, 12), 6, 0x40ffffff)

    # --- infos
    sx, sy, sw, _ = STAT["info"]
    text(d, f"StatMonitor v2.3 by SP · Natrux {version}".strip(), sx, sy + 60, 56, 0xafffffff, align="c",
         width=sw)
    text(d, f"{times[0]} - {time.strftime('%H:%M', time.localtime(b))} • "
            f"{time.strftime('%d %B %Y', time.localtime(b))}", sx, sy + 140, 56, 0xffffda3d, align="c", width=sw)
    text(d, f"Honey reading: {honey_source or 'built-in digits'}", sx, sy + 220, 56, 0xff4cff4c,
         align="c", width=sw)
    text(d, "Linux • Sober", sx, sy + 300, 56, 0xff00ccff, align="c", width=sw)
    text(d, "github.com/Nezz28/Natrux", sx, sy + 380, 56, 0xff8a8aff, align="c", width=sw)

    buf = io.BytesIO()
    im.convert("RGB").save(buf, "PNG", optimize=True)
    return buf.getvalue()


def hms(s):
    s = int(max(s, 0))
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"


def _act_at(stats, t):
    kind = "other"
    for tt, k in stats.activity:
        if tt > t:
            break
        kind = k
    return kind


def _pie(d, parts, sx, sy, sw, pie_y, sq_y, txt_y):
    total = sum(parts.values()) or 1
    ang = -90.0
    cx = sx + sw // 2 - 464
    for i, (k, label) in enumerate((("gather", "Gather"), ("convert", "Convert"), ("other", "Other"))):
        sweep = 360 * parts[k] / total
        if sweep > 0.2:
            d.pieslice(P(cx, sy + pie_y, cx + 280, sy + pie_y + 280), ang, ang + sweep, fill=rgba(COLORS[k]))
        ang += sweep
        rrect(d, (sx + sw // 2 + 74, sy + sq_y + i * 88, 44, 44), 4, COLORS[k])
        text(d, label, sx, sy + txt_y + i * 88, 48, 0xcfffffff, align="r", width=sw // 2 + 56)
        text(d, hms(parts[k]), sx + sw // 2 + 135, sy + txt_y + i * 88, 48, 0xefffffff)
        text(d, f"{100 * parts[k] / total:.0f}%", sx, sy + txt_y + i * 88, 48, 0xefffffff, align="r",
             width=sw // 2 + 476)
