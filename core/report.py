"""Statistiques de la session, lecture du miel à l'écran et graphique du miel par heure
(pour les messages Discord)."""
import io
import re
import shutil
import subprocess
import time

from PIL import Image, ImageDraw, ImageFilter, ImageFont

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None

_HONEY_RE = re.compile(r"^\d{1,3}(,\d{3})*$")


def fmt(n):
    """54719419908963 -> « 54.72T »"""
    if n is None:
        return "—"
    n = float(n)
    for unit, v in (("Q", 1e15), ("T", 1e12), ("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if abs(n) >= v:
            return f"{n / v:.2f}{unit}"
    return f"{n:.0f}"


def duration(s):
    s = int(s)
    return f"{s // 3600}h{s // 60 % 60:02d}" if s >= 3600 else f"{s // 60} min"


# ---------------------------------------------------------------- lecture du miel
def ocr_available():
    return shutil.which("tesseract") is not None and np is not None


def _ocr(img):
    buf = io.BytesIO()
    img.save(buf, "PNG")
    try:
        p = subprocess.run(["tesseract", "stdin", "stdout", "--psm", "7",
                            "-c", "tessedit_char_whitelist=0123456789,",
                            "-c", "load_system_dawg=0", "-c", "load_freq_dawg=0"],
                           input=buf.getvalue(), capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return p.stdout.decode(errors="ignore").strip().replace(" ", "")


def ocr_text(img, psm=11):
    """Texte libre (titres de quête, minuteurs…). Image PIL ; agrandie et passée en noir et blanc."""
    if not ocr_available() or img is None:
        return ""
    g = img.convert("L")
    g = g.resize((g.width * 3, g.height * 3), Image.LANCZOS)
    buf = io.BytesIO()
    g.save(buf, "PNG")
    try:
        p = subprocess.run(["tesseract", "stdin", "stdout", "--psm", str(psm)],
                           input=buf.getvalue(), capture_output=True, timeout=15)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return p.stdout.decode(errors="ignore")


def ocr_words(img, psm=11):
    """Mots lus avec leur position : [(texte, x, y, l, h)] en pixels de l'image donnée."""
    if not ocr_available() or img is None:
        return []
    g = img.convert("L")
    g = g.resize((g.width * 3, g.height * 3), Image.LANCZOS)
    buf = io.BytesIO()
    g.save(buf, "PNG")
    try:
        p = subprocess.run(["tesseract", "stdin", "stdout", "--psm", str(psm), "tsv"],
                           input=buf.getvalue(), capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return []
    out = []
    for line in p.stdout.decode(errors="ignore").splitlines()[1:]:
        c = line.split("\t")
        if len(c) >= 12 and c[11].strip():
            try:
                out.append((c[11].strip(), int(c[6]) // 3, int(c[7]) // 3, int(c[8]) // 3, int(c[9]) // 3))
            except ValueError:
                pass
    return out


_DUR = [
    (re.compile(r"(\d{1,2})\s*h\D{0,3}(\d{1,2})\s*m", re.I), lambda m: int(m[1]) * 3600 + int(m[2]) * 60),
    (re.compile(r"(\d{1,2}):(\d{2}):(\d{2})"), lambda m: int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])),
    (re.compile(r"(\d{1,3})\s*m(?:in)?\D{0,3}(\d{1,2})\s*s", re.I), lambda m: int(m[1]) * 60 + int(m[2])),
    (re.compile(r"(?<![\d:])(\d{1,2}):(\d{2})(?![\d:])"), lambda m: int(m[1]) * 60 + int(m[2])),
    (re.compile(r"(\d{1,3})\s*(?:min|minutes|m)\b", re.I), lambda m: int(m[1]) * 60),
]


def parse_duration(text):
    """Premier temps restant lisible dans un texte (« 52:10 », « 1h 05m », « 12 min »…), en s."""
    for rx, conv in _DUR:
        m = rx.search(text or "")
        if m:
            v = conv(m)
            if 0 < v <= 24 * 3600:
                return v
    return None


def _wide_digits(line, commas, x0):
    """Même lecture pour la police plus large (8 px par chiffre) arrivée avec Beesmas 2026."""
    from .honey_digits import DIGITS_WIDE
    if line.shape[0] != 9:
        return None
    tpl = []
    for d, shapes in DIGITS_WIDE.items():
        a, b = (np.array([int(ch, 16) for ch in s], dtype=float).reshape(9, 8) for s in shapes)
        for t in (a, b, np.pad(a, ((0, 0), (1, 0)))[:, :8]):
            t = t - t.mean()
            tpl.append((d, t / np.linalg.norm(t)))
    xs = [commas[0] - 8 * k for k in (3, 2, 1) if commas[0] - 8 * k >= x0 - 2]
    for cx in commas:
        xs += [cx + 3 + 8 * k for k in range(3)]
    out = ""
    for x in xs:
        if x < 0 or x + 8 > line.shape[1]:
            return None
        c = line[:, x:x + 8].astype(float)
        c = c - c.mean()
        n = np.linalg.norm(c)
        if n == 0:
            return None
        best = {}
        for d, t in tpl:
            best[d] = max(best.get(d, -1.0), float((c * t).sum() / n))
        (s1, d1), (s2, _d2) = sorted(((v, d) for d, v in best.items()), reverse=True)[:2]
        if s1 < 0.85 or s1 - s2 < 0.08:
            return None
        out += d1
    return int(out) if out else None


def _honey_digits(yellow):
    """Lit le compteur sans tesseract : on repère les virgules (petites taches en bas de la ligne),
    les chiffres sont à pas fixe autour d'elles, et chacun est comparé aux chiffres appris
    (core/honey_digits.py). Renvoie l'entier, ou None si un seul chiffre est douteux."""
    from .honey_digits import DIGITS
    m = yellow > 70
    cols = m.any(0)
    comps, x, W = [], 0, m.shape[1]
    while x < W:
        if cols[x]:
            x0 = x
            while x < W and cols[x]:
                x += 1
            r = np.where(m[:, x0:x].any(1))[0]
            comps.append((x0, x, r[0], r[-1] + 1))
        else:
            x += 1
    if not comps:
        return None
    main = [comps[0]]                     # le nombre lui-même, pas le « (+5,694/sec) » à droite
    for c in comps[1:]:
        if c[0] - main[-1][1] > 10:
            break
        main.append(c)
    tall = [c for c in main if c[3] - c[2] > 5]
    if not tall:
        return None
    top, bot = min(c[2] for c in tall), max(c[3] for c in tall)
    commas = [c[0] for c in main if c[2] >= top + (bot - top) * 0.6 and c[1] - c[0] <= 3]
    if not commas:
        return None
    if len(commas) < 2 or commas[1] - commas[0] == 27:
        v = _wide_digits(yellow[top:bot], commas, main[0][0])
        if v is not None or len(commas) >= 2:
            return v
    p = (commas[1] - commas[0] - 4) / 3 if len(commas) >= 2 else 7.0     # pas entre deux chiffres
    if not 5 <= p <= 12:
        return None
    xs, k = [], 1
    while k <= 3 and commas[0] - round(p * k) >= main[0][0] - 2:
        xs.insert(0, commas[0] - round(p * k))
        k += 1
    for cx in commas:
        xs += [cx + round(4 * p / 7) + round(p * k) for k in range(3)]
    w = round(p) - 1
    tpl = {d: np.array(v) for d, v in DIGITS.items()}
    out = ""
    for x in xs:
        if x < 0 or x + w > W:
            return None
        cell = Image.fromarray(yellow[top:bot, x:x + w].astype("uint8")).resize((6, 9), Image.BILINEAR)
        c = np.asarray(cell).astype(float)
        c -= c.mean()
        n = np.linalg.norm(c)
        if n == 0:
            return None
        c /= n
        scores = sorted(((float((c * t).sum()), d) for d, t in tpl.items()), reverse=True)
        if scores[0][0] < 0.85 or scores[0][0] - scores[1][0] < 0.08:
            return None
        out += scores[0][1]
    return int(out) if out else None


def read_honey(img):
    """Nombre de miel affiché en haut de l'écran (barre « Honey »), ou None si la lecture est douteuse.
    D'abord avec les chiffres appris (pas besoin de tesseract), sinon avec tesseract : deux réglages
    de lecture doivent alors donner le même nombre, au bon format (groupes de 3 chiffres)."""
    if img is None or np is None:
        return None
    W = img.size[0]
    c = W // 2
    crop = np.asarray(img.convert("RGB").crop((c - 245, 22, c - 10, 58))).astype(int)
    yellow = np.clip((crop[..., 0] + crop[..., 1]) / 2 - crop[..., 2], 0, 255)   # texte jaune du miel
    try:
        v = _honey_digits(yellow)
    except (ValueError, IndexError):
        v = None
    if v is not None or not ocr_available():
        return v
    reads = []
    for thr in (60, 80):
        m = Image.fromarray(np.where(yellow > thr, 0, 255).astype("uint8"))
        m = m.resize((m.width * 4, m.height * 4), Image.LANCZOS).filter(ImageFilter.GaussianBlur(1))
        reads.append(_ocr(m.point(lambda v: 0 if v < 128 else 255)))
    if reads[0] and reads[0] == reads[1] and _HONEY_RE.match(reads[0]):
        return int(reads[0].replace(",", ""))
    return None


# ---------------------------------------------------------------- statistiques
def earned(values):
    """Miel gagné sur une suite de lectures : la somme des hausses. Un achat fait baisser le compteur ;
    « dernier moins premier » donnait alors 0 miel par heure jusqu'à la fin de la session."""
    values = list(values)
    return sum(max(b - a, 0) for a, b in zip(values, values[1:]))


class Stats:
    def __init__(self):
        self.start = time.time()
        self.cycles = 0
        self.quests = 0
        self.collects = 0
        self.converts = 0
        self.disconnects = 0
        self.boss_kills = 0
        self.vic_kills = 0
        self.bug_kills = 0
        self.planters = 0
        self.sbuffs = []                # [(temps, {buff: valeur})] : StatMonitor, toutes les 6 s
        self.field_time = {}            # champ -> secondes
        self.honey = []                 # [(temps, miel)]
        self.bag = []                   # [(temps, %)]
        self.buffs = []                 # [(temps, haste, coconut, haste+, ours, oil, smoothie)]
        self.activity = [(self.start, "other")]     # [(temps, "gather" | "convert" | "other")]
        self.last_report = self.start

    def add_honey(self, value):
        if value is None:
            return
        if self.honey and value < self.honey[-1][1] * 0.5:
            # moitié moins d'un coup : lecture aberrante, sauf si la suivante le confirme (gros achat)
            low, self._honey_low = getattr(self, "_honey_low", None), value
            if low is None or not low * 0.9 <= value <= low * 1.5:
                return
        self._honey_low = None
        self.honey.append((time.time(), value))

    def add_bag(self, pct):
        if pct is not None:
            self.bag.append((time.time(), int(pct)))

    def add_buffs(self, b):
        if b is not None:
            self.buffs.append((time.time(),) + tuple(int(v) for v in b[:6]))

    def set_activity(self, kind):
        if kind != self.activity[-1][1]:
            self.activity.append((time.time(), kind))

    def activity_time(self, a, b):
        """Secondes passées à récolter / convertir / autre entre a et b."""
        out = {"gather": 0.0, "convert": 0.0, "other": 0.0}
        acts = self.activity + [(b, None)]
        for (t0, kind), (t1, _) in zip(acts, acts[1:]):
            lo, hi = max(t0, a), min(t1, b)
            if hi > lo:
                out[kind] += hi - lo
        return out

    def earned_between(self, a, b):
        """Miel gagné entre deux moments, None sans deux lectures."""
        before = [v for t, v in self.honey if t <= a][-1:]
        pts = before + [v for t, v in self.honey if a < t <= b]
        return earned(pts) if len(pts) >= 2 else None

    @property
    def gained(self):
        return earned(v for _t, v in self.honey) if len(self.honey) >= 2 else None

    def per_hour(self):
        """Miel gagné pendant chaque heure de la session : [(n° d'heure, gain)]."""
        if len(self.honey) < 2:
            return []
        out = []
        t0 = self.start
        hours = int((self.honey[-1][0] - t0) // 3600) + 1
        for h in range(hours):
            a, b = t0 + h * 3600, t0 + (h + 1) * 3600
            pts = [v for t, v in self.honey if a <= t < b]
            before = [v for t, v in self.honey if t < a]
            if pts:
                out.append((h + 1, earned(before[-1:] + pts)))
        return out

    def fields_text(self):
        if not self.field_time:
            return "—"
        top = sorted(self.field_time.items(), key=lambda kv: -kv[1])[:5]
        return "\n".join(f"{f}: {duration(s)}" for f, s in top)


# ---------------------------------------------------------------- graphique
def _font(size):
    for path in ("/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                 "/usr/share/fonts/google-noto/NotoSans-Bold.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def honey_chart(stats):
    """PNG (octets) : barres du miel gagné par heure. None s'il n'y a pas encore de données."""
    data = stats.per_hour()
    if not data:
        return None
    W, H = 900, 420
    pad_l, pad_r, pad_t, pad_b = 90, 30, 60, 60
    img = Image.new("RGB", (W, H), (32, 32, 39))
    d = ImageDraw.Draw(img)
    d.text((pad_l, 18), "Honey gained per hour", font=_font(22), fill=(241, 241, 244))
    top = max(v for _, v in data) or 1
    ch, cw = H - pad_t - pad_b, W - pad_l - pad_r
    for i in range(5):                                   # lignes de repère
        y = pad_t + ch - ch * i / 4
        d.line([(pad_l, y), (W - pad_r, y)], fill=(48, 48, 58), width=1)
        d.text((10, y - 8), fmt(top * i / 4), font=_font(14), fill=(141, 141, 154))
    n = len(data)
    slot = cw / max(n, 1)
    bw = min(70, slot * 0.6)
    for i, (h, v) in enumerate(data):
        x = pad_l + slot * i + (slot - bw) / 2
        y = pad_t + ch - ch * v / top
        d.rounded_rectangle([x, y, x + bw, pad_t + ch], radius=6, fill=(245, 179, 1))
        d.text((x + bw / 2, y - 18), fmt(v), font=_font(14), fill=(241, 241, 244), anchor="mt")
        d.text((x + bw / 2, pad_t + ch + 10), f"Hour {h}", font=_font(14), fill=(141, 141, 154), anchor="mt")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def png(img, max_w=1280):
    """Capture d'écran -> PNG (octets), réduite si besoin."""
    if img is None:
        return None
    img = img.convert("RGB")
    if img.width > max_w:
        img = img.resize((max_w, round(img.height * max_w / img.width)))
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()
