"""Rapport horaire en image (pour Discord), dans l'esprit du StatMonitor de Natro :
miel par seconde, sac, buffs, dernière heure, session et compteurs."""
import io
import os
import time

from PIL import Image, ImageDraw, ImageFont

from .report import duration, fmt

FONT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")

BG = (17, 17, 19)
PANEL = (27, 27, 31)
BORDER = (44, 44, 51)
GRID = (44, 44, 51)
TEXT = (240, 240, 243)
MUTED = (150, 150, 162)
HONEY = (250, 204, 21)
GREEN = (120, 214, 110)
ORANGE = (245, 158, 11)
GRAY = (110, 116, 130)
BLUE = (59, 130, 246)
RED = (248, 113, 113)

ACT_COLORS = {"gather": GREEN, "convert": HONEY, "other": GRAY}
BUFF_ROWS = [(2, "Coconut haste", (255, 190, 90)), (3, "Haste+", (230, 230, 240)),
             (4, "Bear morph", (176, 120, 72)), (5, "Oil", (240, 200, 60)),
             (6, "Super smoothie", (130, 200, 255))]

_fonts = {}


def font(size, weight="Bold"):
    key = (size, weight)
    if key not in _fonts:
        try:
            _fonts[key] = ImageFont.truetype(os.path.join(FONT_DIR, f"Geist-{weight}.ttf"), size)
        except OSError:
            try:
                _fonts[key] = ImageFont.truetype("DejaVuSans-Bold.ttf", size)
            except OSError:
                _fonts[key] = ImageFont.load_default()
    return _fonts[key]


def mono(size):
    key = ("mono", size)
    if key not in _fonts:
        try:
            _fonts[key] = ImageFont.truetype(os.path.join(FONT_DIR, "GeistMono-SemiBold.ttf"), size)
        except OSError:
            _fonts[key] = font(size)
    return _fonts[key]


def hms(s):
    s = int(max(s, 0))
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"


# ------------------------------------------------------------------ petits outils de dessin
def panel(d, box, title=None):
    d.rounded_rectangle(box, radius=18, fill=PANEL, outline=BORDER, width=2)
    if title:
        d.text(((box[0] + box[2]) / 2, box[1] + 22), title, font=font(26), fill=TEXT, anchor="mt")


class Axis:
    """Axe du temps de a à b, sur les pixels x0..x1."""

    def __init__(self, a, b, x0, x1):
        self.a, self.b, self.x0, self.x1 = a, b, x0, x1

    def x(self, t):
        return self.x0 + (self.x1 - self.x0) * (t - self.a) / max(self.b - self.a, 1)

    def t(self, x):
        return self.a + (self.b - self.a) * (x - self.x0) / max(self.x1 - self.x0, 1)


def time_ticks(d, ax, y, step_min=10):
    for x in range(int(ax.x0), int(ax.x1) + 1, max(int((ax.x1 - ax.x0) / 60), 4)):
        d.line([(x, y), (x, y + 5)], fill=GRID)
    t = (int(ax.a) // (step_min * 60) + 1) * step_min * 60
    for tt in range(t, int(ax.b) + 1, step_min * 60):
        x = ax.x(tt)
        d.line([(x, y), (x, y + 10)], fill=MUTED, width=2)
        d.text((x, y + 16), time.strftime("%H:%M", time.localtime(tt)), font=font(20, "SemiBold"),
               fill=TEXT, anchor="mt")


def vgrid(d, ax, top, bottom, step_min=10):
    t = (int(ax.a) // (step_min * 60) + 1) * step_min * 60
    for tt in range(t, int(ax.b) + 1, step_min * 60):
        x = ax.x(tt)
        d.line([(x, top), (x, bottom)], fill=GRID, width=1)


def activity_bands(img, stats, ax, top, bottom):
    """Bandes de couleur derrière les courbes : conversion (miel), autre (gris)."""
    over = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(over)
    acts = stats.activity + [(ax.b, None)]
    for (t0, kind), (t1, _) in zip(acts, acts[1:]):
        if kind in (None, "gather") or t1 <= ax.a or t0 >= ax.b:
            continue
        x0, x1 = ax.x(max(t0, ax.a)), ax.x(min(t1, ax.b))
        c = ACT_COLORS[kind]
        od.rectangle([x0, top, max(x1, x0 + 1), bottom], fill=c + (70,))
    img.alpha_composite(over)


def step_series(points, a, b):
    """[(t, v)] → valeur à chaque instant (en escalier), limitée à [a, b]."""
    pts = [(t, v) for t, v in points if t <= b]
    before = [p for p in pts if p[0] < a]
    inside = [p for p in pts if p[0] >= a]
    return ([(a, before[-1][1])] if before else []) + inside


def value_at(series, t):
    v = None
    for tt, vv in series:
        if tt > t:
            break
        v = vv
    return v


# ------------------------------------------------------------------ graphiques
def honey_rate(stats, a, b):
    """Miel par seconde entre deux lectures du compteur : [(t_début, t_fin, miel/s)]."""
    pts = [(t, v) for t, v in stats.honey if t <= b]
    out = []
    for (t0, v0), (t1, v1) in zip(pts, pts[1:]):
        if t1 <= a or t1 - t0 <= 0:
            continue
        out.append((max(t0, a), t1, max(v1 - v0, 0) / (t1 - t0)))
    return out


def chart_rate(img, d, stats, box, a, b):
    panel(d, box, "HONEY/SEC")
    x0, y0, x1, y1 = box[0] + 120, box[1] + 64, box[2] - 40, box[3] - 64
    ax = Axis(a, b, x0, x1)
    rate = honey_rate(stats, a, b)
    top = max([r for _, _, r in rate] + [1]) * 1.05
    for i in range(5):
        y = y1 - (y1 - y0) * i / 4
        d.line([(x0, y), (x1, y)], fill=GRID)
        d.text((x0 - 14, y), fmt(top * i / 4), font=font(19, "SemiBold"), fill=TEXT, anchor="rm")
    vgrid(d, ax, y0, y1)
    activity_bands(img, stats, ax, y0, y1)
    if rate:
        poly = [(ax.x(rate[0][0]), y1)]
        for t0, t1, r in rate:
            y = y1 - (y1 - y0) * r / top
            poly += [(ax.x(t0), y), (ax.x(t1), y)]
        poly.append((ax.x(rate[-1][1]), y1))
        over = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(over).polygon(poly, fill=GREEN + (150,))
        img.alpha_composite(over)
        d.line(poly[1:-1], fill=(170, 240, 150), width=3)
    else:
        d.text(((x0 + x1) / 2, (y0 + y1) / 2), "Not enough honey readings yet", font=font(22),
               fill=MUTED, anchor="mm")
    time_ticks(d, ax, y1 + 4)


def chart_bag(img, d, stats, box, a, b):
    panel(d, box, "BACKPACK")
    x0, y0, x1, y1 = box[0] + 120, box[1] + 64, box[2] - 40, box[3] - 64
    ax = Axis(a, b, x0, x1)
    for i, lab in enumerate(("0%", "50%", "100%")):
        y = y1 - (y1 - y0) * i / 2
        d.line([(x0, y), (x1, y)], fill=GRID)
        d.text((x0 - 14, y), lab, font=font(19, "SemiBold"), fill=TEXT, anchor="rm")
    vgrid(d, ax, y0, y1)
    series = step_series(stats.bag, a, b)
    if series:
        last_t = series[-1][0]
        for x in range(int(ax.x(series[0][0])), int(min(ax.x(min(b, last_t + 30)), x1)) + 1):
            v = value_at(series, ax.t(x))
            if v is None:
                continue
            f = min(max(v, 0), 100) / 100
            c = (GREEN if f < 0.5 else
                 tuple(int(GREEN[k] + (ORANGE[k] - GREEN[k]) * (f - 0.5) / 0.3) for k in range(3)) if f < 0.8
                 else tuple(int(ORANGE[k] + (RED[k] - ORANGE[k]) * (f - 0.8) / 0.2) for k in range(3)))
            y = y1 - (y1 - y0) * f
            d.line([(x, y1), (x, y)], fill=tuple(int(v * 0.55) for v in c))
            d.line([(x, y), (x, y + 2)], fill=c)
    else:
        d.text(((x0 + x1) / 2, (y0 + y1) / 2), "No bag readings", font=font(22), fill=MUTED, anchor="mm")
    time_ticks(d, ax, y1 + 4)


def chart_buffs(img, d, stats, box, a, b):
    panel(d, box, "BUFF UPTIME")
    x0, x1 = box[0] + 200, box[2] - 40
    ax = Axis(a, b, x0, x1)
    buffs = [p for p in stats.buffs if p[0] <= b]
    y = box[1] + 70
    # haste : nombre de piles, de 0 à 10
    h = 120
    hs = step_series([(p[0], p[1]) for p in buffs], a, b)
    peak = max([v for t, v in hs if t >= a] + [0])
    d.text((box[0] + 30, y + 30), "Haste", font=font(24), fill=TEXT)
    d.text((box[0] + 30, y + 62), f"x0-10 · max x{peak}", font=font(18, "SemiBold"), fill=MUTED)
    d.line([(x0, y + h), (x1, y + h)], fill=GRID)
    vgrid(d, ax, y, y + h)
    if hs:
        for x in range(int(ax.x(hs[0][0])), int(min(ax.x(min(b, hs[-1][0] + 30)), x1)) + 1):
            v = value_at(hs, ax.t(x)) or 0
            if v:
                yy = y + h - h * min(v, 10) / 10
                d.line([(x, y + h), (x, yy)], fill=(80, 80, 88))
                d.line([(x, yy), (x, yy + 2)], fill=(235, 235, 240))
    y += h + 22
    # les autres : actif / pas actif
    for idx, name, color in BUFF_ROWS:
        rh = 34
        d.text((box[0] + 30, y + rh / 2), name, font=font(20, "SemiBold"), fill=TEXT, anchor="lm")
        d.rectangle([x0, y, x1, y + rh], fill=(22, 22, 25))
        ser = step_series([(p[0], p[idx]) for p in buffs], a, b)
        on = None
        for x in range(int(x0), int(x1) + 1):
            v = value_at(ser, ax.t(x)) if ser and ax.t(x) <= ser[-1][0] + 30 else 0
            if v and on is None:
                on = x
            if (not v or x == int(x1)) and on is not None:
                d.rectangle([on, y + 3, x, y + rh - 3], fill=color)
                on = None
        y += rh + 14
    if not buffs:
        d.text(((x0 + x1) / 2, box[1] + 130), "Needs screen detection", font=font(22), fill=MUTED,
               anchor="mm")
    time_ticks(d, ax, box[3] - 54)


def pie(d, center, r, parts, legend_x):
    total = sum(parts.values()) or 1
    ang = -90.0
    cx, cy = center
    for kind in ("gather", "convert", "other"):
        sweep = 360 * parts[kind] / total
        if sweep > 0.3:
            d.pieslice([cx - r, cy - r, cx + r, cy + r], ang, ang + sweep, fill=ACT_COLORS[kind])
        ang += sweep
    if not sum(parts.values()):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=GRID, width=3)
    for i, kind in enumerate(("gather", "convert", "other")):
        yy = cy - 46 + i * 40
        d.text((legend_x, yy), kind.capitalize(), font=font(21, "SemiBold"), fill=MUTED, anchor="rm")
        d.rectangle([legend_x + 10, yy - 9, legend_x + 28, yy + 9], fill=ACT_COLORS[kind])
        d.text((legend_x + 38, yy), hms(parts[kind]), font=mono(20), fill=TEXT, anchor="lm")
        d.text((legend_x + 160, yy), f"{100 * parts[kind] / total:.0f}%", font=font(21, "SemiBold"),
               fill=TEXT, anchor="lm")


def curve(img, d, stats, box, a, b, color, step_label):
    x0, y0, x1, y1 = box
    pts = step_series(stats.honey, a, b)
    d.rectangle(box, fill=(22, 22, 25))
    if len(pts) < 2:
        d.text(((x0 + x1) / 2, (y0 + y1) / 2), "No honey readings yet", font=font(18), fill=MUTED,
               anchor="mm")
        return
    lo, hi = min(v for _, v in pts), max(v for _, v in pts)
    if hi == lo:
        hi = lo + 1
    ax = Axis(a, b, x0 + 70, x1 - 8)
    for i in range(3):
        y = y1 - 10 - (y1 - y0 - 20) * i / 2
        d.line([(x0 + 70, y), (x1, y)], fill=GRID)
        d.text((x0 + 62, y), fmt(lo + (hi - lo) * i / 2), font=font(14, "SemiBold"), fill=TEXT, anchor="rm")
    activity_bands(img, stats, ax, y0 + 4, y1 - 4)
    line = [(ax.x(t), y1 - 10 - (y1 - y0 - 20) * (v - lo) / (hi - lo)) for t, v in pts]
    over = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(over).polygon([(line[0][0], y1 - 4)] + line + [(line[-1][0], y1 - 4)], fill=color + (150,))
    img.alpha_composite(over)
    d.line(line, fill=color, width=3)
    t = (int(a) // step_label + 1) * step_label
    for tt in range(t, int(b) + 1, step_label):
        d.text((ax.x(tt), y1 + 6), time.strftime("%H:%M", time.localtime(tt)), font=font(14, "SemiBold"),
               fill=TEXT, anchor="mt")


def kv(d, x, y, key, value, extra=None, extra_color=MUTED):
    d.text((x, y), key, font=font(24, "SemiBold"), fill=MUTED, anchor="rm")
    d.text((x + 30, y), value, font=font(24), fill=TEXT, anchor="lm")
    if extra:
        w = d.textlength(value, font=font(24))
        d.text((x + 42 + w, y), extra, font=font(20, "SemiBold"), fill=extra_color, anchor="lm")


# ------------------------------------------------------------------ le rapport
def render(stats, a=None, b=None, version="", honey_source=""):
    """PNG (octets) du rapport de la période a..b (par défaut : la dernière heure)."""
    b = b or time.time()
    a = a or b - 3600
    W, H = 1800, 1330
    img = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(img)

    left, right = (30, 1210), (1240, 1770)
    chart_rate(img, d, stats, (left[0], 30, left[1], 400), a, b)
    chart_bag(img, d, stats, (left[0], 420, left[1], 700), a, b)
    chart_buffs(img, d, stats, (left[0], 720, left[1], 1300), a, b)

    cx = (right[0] + right[1]) // 2
    now_honey = stats.honey[-1][1] if stats.honey else None

    # --- dernière heure
    box = (right[0], 30, right[1], 470)
    panel(d, box, "LAST HOUR")
    ha, hb = stats.honey_at(a), stats.honey_at(b)
    earned = (hb - ha) if ha is not None and hb is not None else None
    session_h = max(b - stats.start, 1) / 3600
    gained = stats.gained
    avg = gained / session_h if gained is not None and session_h >= 0.05 else None
    trend = None
    if earned is not None and avg:
        pct = 100 * (earned - avg) / avg
        trend = (f"({pct:+.0f}%)", GREEN if pct >= 0 else RED)
    kv(d, cx + 40, box[1] + 80, "Honey earned", fmt(earned) if earned is not None else "—")
    kv(d, cx + 40, box[1] + 116, "Hourly average", fmt(avg) if avg else "—", *(trend or (None,)))
    pie(d, (right[0] + 100, box[1] + 220), 70, stats.activity_time(a, b), right[0] + 290)
    curve(img, d, stats, (right[0] + 20, box[1] + 310, right[1] - 20, box[3] - 40), a, b, GREEN, 600)

    # --- session
    box = (right[0], 490, right[1], 930)
    panel(d, box, "SESSION")
    kv(d, cx + 40, box[1] + 80, "Current honey", fmt(now_honey) if now_honey is not None else "—")
    kv(d, cx + 40, box[1] + 116, "Session honey", fmt(gained) if gained is not None else "—")
    kv(d, cx + 40, box[1] + 152, "Session time", hms(b - stats.start))
    pie(d, (right[0] + 100, box[1] + 250), 70, stats.activity_time(stats.start, b), right[0] + 290)
    step = 600 if b - stats.start < 3 * 3600 else 3600 * max(1, int((b - stats.start) / 3600 / 6))
    curve(img, d, stats, (right[0] + 20, box[1] + 340, right[1] - 20, box[3] - 40), stats.start, b, BLUE, step)

    # --- compteurs
    box = (right[0], 950, right[1], 1180)
    panel(d, box, "STATS")
    for i, (k, v) in enumerate((("Cycles", stats.cycles), ("Bag converts", stats.converts),
                                ("Quests done", stats.quests), ("Collects", stats.collects),
                                ("Disconnects", stats.disconnects))):
        kv(d, cx + 40, box[1] + 70 + i * 30, k, str(v))

    # --- pied
    box = (right[0], 1200, right[1], 1300)
    panel(d, box)
    d.text((cx, box[1] + 28), f"Natrux {version}".strip(), font=font(22), fill=HONEY, anchor="mm")
    d.text((cx, box[1] + 56), time.strftime("%H:%M", time.localtime(a)) + " – "
           + time.strftime("%H:%M · %d %b %Y", time.localtime(b)), font=font(20, "SemiBold"), fill=TEXT,
           anchor="mm")
    if honey_source:
        d.text((cx, box[1] + 82), f"Honey reading: {honey_source} · Linux / Sober", font=font(17, "SemiBold"),
               fill=MUTED, anchor="mm")

    buf = io.BytesIO()
    img.convert("RGB").save(buf, "PNG", optimize=True)
    return buf.getvalue()


def fields_line(stats):
    """« Pine Tree 42 min · Rose 10 min » pour le texte du message."""
    if not stats.field_time:
        return ""
    top = sorted(stats.field_time.items(), key=lambda kv: -kv[1])[:4]
    return " · ".join(f"{f} {duration(s)}" for f, s in top)
