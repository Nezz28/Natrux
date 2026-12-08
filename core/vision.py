"""Détection à l'écran, portée de Natro Macro (Gdip_ImageSearch, couleurs de la ruche,
barre du sac…). Tout est facultatif : sans capture d'écran, la macro passe en mode
« à l'aveugle » (temps fixes), comme Natro sans détection.
"""
import os
import time

try:
    import numpy as np
    NUMPY_OK = True
except ImportError:  # pragma: no cover
    NUMPY_OK = False

from PIL import Image

IMG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "natro", "images")

# Couleurs de la ruche (nm_image_assets/reset/bitmaps.ahk) — blocs 22x4
HIVE_COLORS = [0xd28f0c, 0xc08200, 0x916507, 0x845c00, 0xb97e03, 0xaa7400, 0xffb325, 0x694a00, 0xe39d1f, 0xa28645]
SPAWN_COLORS = [0x937B1F, 0x796615, 0xC1AE55, 0x957A70, 0x988a55, 0xc3bca5]


def _rgb(c):
    return ((c >> 16) & 255, (c >> 8) & 255, c & 255)


class Template:
    def __init__(self, name):
        im = Image.open(os.path.join(IMG_DIR, name + ".png")).convert("RGBA")
        a = np.asarray(im).astype(np.int16)
        self.h, self.w = a.shape[:2]
        ys, xs = np.nonzero(a[:, :, 3] >= 128)
        self.points = list(zip(ys.tolist(), xs.tolist()))
        self.colors = [a[y, x, :3] for y, x in self.points]
        # ordre de test mélangé (pixels éloignés d'abord : élimine plus vite les mauvaises positions)
        perm = np.random.RandomState(0).permutation(len(self.points))
        self.py, self.px = ys[perm], xs[perm]
        self.pc = a[ys, xs, :3][perm]


_TEMPLATES = {}


def template(name):
    if name not in _TEMPLATES:
        _TEMPLATES[name] = Template(name)
    return _TEMPLATES[name]


def find(hay, tpl, variation, last=False):
    """Cherche un modèle (pixels transparents ignorés). Renvoie (x, y) ou None.
    last=True : renvoie la correspondance la plus basse (recherche de bas en haut)."""
    H, W = hay.shape[:2]
    if H < tpl.h or W < tpl.w or not tpl.points:
        return None
    oh, ow = H - tpl.h + 1, W - tpl.w + 1
    hay = hay[:, :, :3]
    n = len(tpl.py)
    # 1) quelques pixels testés sur toutes les positions possibles
    cand = None
    i = 0
    while i < n:
        y, x = int(tpl.py[i]), int(tpl.px[i])
        ok = np.all(np.abs(hay[y:y + oh, x:x + ow] - tpl.pc[i]) <= variation, axis=2)
        cand = ok if cand is None else (cand & ok)
        i += 1
        if i >= 3 and (i >= 12 or cand.sum() <= 2000):
            break
    ys, xs = np.nonzero(cand)
    # 2) le reste des pixels, seulement aux positions encore possibles
    while len(ys) and i < n:
        keep = np.all(np.abs(hay[ys + int(tpl.py[i]), xs + int(tpl.px[i])] - tpl.pc[i]) <= variation, axis=1)
        if not keep.all():
            ys, xs = ys[keep], xs[keep]
        i += 1
    if not len(ys):
        return None
    j = -1 if last else 0
    return (int(xs[j]), int(ys[j]))


def count_blocks(hay, rgb, variation, bw=22, bh=4, limit=None):
    """Nombre de positions où un bloc bw x bh de couleur unie correspond (Instances de Gdip)."""
    H, W = hay.shape[:2]
    if H < bh or W < bw:
        return 0
    m = np.all(np.abs(hay[:, :, :3] - np.array(rgb, dtype=np.int16)) <= variation, axis=2).astype(np.int32)
    ii = np.pad(m.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    s = ii[bh:, bw:] - ii[:-bh, bw:] - ii[bh:, :-bw] + ii[:-bh, :-bw]
    n = int((s == bw * bh).sum())
    return n if limit is None else min(n, limit)


def natro_bag_percent(c):
    """Pourcentage du sac à partir de la couleur de la barre (nm_backpackPercent de Natro)."""
    r = c & 0xFF0000
    gb = c & 0x00FFFF
    if r <= 0x690000:
        if r <= 0x4B0000:
            if r <= 0x420000:
                if r <= 0x410000 and gb <= 0x00FF80 and gb > 0x00FF86:
                    return 0
                if r > 0x410000 and gb <= 0x00FF80 and gb > 0x00FC85:
                    return 5
                return 0
            if r <= 0x470000:
                if r <= 0x440000 and gb <= 0x00FE85 and gb > 0x00F984:
                    return 10
                if r > 0x440000 and gb <= 0x00FB84 and gb > 0x00F582:
                    return 15
                return 0
            if r > 0x470000 and gb <= 0x00F782 and gb > 0x00F080:
                return 20
            return 0
        if r <= 0x5B0000:
            if r <= 0x4F0000 and gb <= 0x00F280 and gb > 0x00EA7D:
                return 25
            if r <= 0x550000 and gb <= 0x00EC7D and gb > 0x00E37A:
                return 30
            if r > 0x550000 and gb <= 0x00E57A and gb > 0x00DA76:
                return 35
            return 0
        if r <= 0x620000 and gb <= 0x00DC76 and gb > 0x00D072:
            return 40
        if r > 0x620000 and gb <= 0x00D272 and gb > 0x00C66D:
            return 45
        return 0
    if r <= 0x9C0000:
        if r <= 0x850000:
            if r <= 0x7B0000:
                if r <= 0x720000 and gb <= 0x00C86D and gb > 0x00BA68:
                    return 50
                if r > 0x720000 and gb <= 0x00BC68 and gb > 0x00AD62:
                    return 55
                return 0
            if r > 0x7B0000 and gb <= 0x00AF62 and gb > 0x009E5C:
                return 60
            return 0
        if r <= 0x900000 and gb <= 0x00A05C and gb > 0x008F55:
            return 65
        if r > 0x900000 and gb <= 0x009155 and gb > 0x007E4E:
            return 70
        return 0
    if r <= 0xC40000:
        if r <= 0xA90000 and gb <= 0x00804E and gb > 0x006C46:
            return 75
        if r <= 0xB60000 and gb <= 0x006E46 and gb > 0x005A3F:
            return 80
        if r > 0xB60000 and gb <= 0x005D3F and gb > 0x004637:
            return 85
        return 0
    if r <= 0xD30000 and gb <= 0x004A37 and gb > 0x00322E:
        return 90
    if c == 0xF70017 or (r >= 0xE00000 and gb <= 0x002427 and gb > 0x001000):
        return 100
    if gb <= 0x00342E:
        return 95
    return 0


class Vision:
    """Fenêtre du jeu = zone de la capture (tout l'écran par défaut, ou zone calibrée)."""

    def __init__(self, cfg, screen):
        self.cfg = cfg
        self.screen = screen
        self.offset_y = None
        self.last_grab_s = None
        self.screen_size = None        # taille de l'écran capturé (avant découpe de la zone du jeu)
        self.forced_off = False
        self._lock = __import__("threading").Lock()

    def available(self):
        return (NUMPY_OK and not self.forced_off and self.cfg.get("vision_enabled", True)
                and self.screen.available())

    def frame(self):
        """Capture du jeu sous forme de tableau numpy int16 (H, W, 3), ou None."""
        if not self.available():
            return None
        with self._lock:
            t = time.monotonic()
            img = self.screen.grab()
            self.last_grab_s = time.monotonic() - t
        if img is None:
            return None
        self.screen_size = img.size
        reg = self.region()
        if reg:
            x1, y1, x2, y2 = reg
            img = img.crop((x1, y1, x2, y2))
        return np.asarray(img.convert("RGB")).astype(np.int16)

    def region(self):
        """Zone du jeu choisie (ignorée en mode arrière-plan : l'écran de gamescope = le jeu)."""
        if getattr(self.screen, "backend", "").startswith("gamescope"):
            return None
        return self.cfg.get("game_region")

    @staticmethod
    def array(img):
        if not NUMPY_OK or img is None:
            return None
        return np.asarray(img.convert("RGB")).astype(np.int16)

    @staticmethod
    def sub(f, x, y, w, h):
        H, W = f.shape[:2]
        x, y = max(int(x), 0), max(int(y), 0)
        return f[y:min(y + int(h), H), x:min(x + int(w), W)]

    def oy(self, f):
        """offsetY de Natro : position de la barre du haut (icône pollen)."""
        if self.offset_y is None and f is not None:
            W = f.shape[1]
            area = self.sub(f, W // 2, 0, 60, 100)
            pos = find(area, template("toppollen"), 20)
            self.offset_y = max(pos[1] - 14, 0) if pos else 0
        return self.offset_y or 0

    def in_game(self, f):
        """Bee Swarm chargé : la barre Honey / Pollen est visible en haut de l'écran
        (son fond sombre, comme Natro, + son texte et sa bordure blancs : un écran de
        chargement noir ne suffit pas)."""
        W = f.shape[1]
        if find(self.sub(f, W // 2, 0, 60, 100), template("toppollen"), 20) is None:
            return False
        band = self.sub(f, W // 2 - 320, 10, 640, 60)
        return int((band[:, :, :3].min(axis=2) > 225).sum()) > 300

    # ----- détecteurs (mêmes zones et tolérances que Natro) -----
    def hive_visible(self, f):
        H, W = f.shape[:2]
        area = self.sub(f, 0, 3 * H // 4, W, H // 4)
        sconf = W ** 2 // 3200
        return any(count_blocks(area, _rgb(c), 4, limit=sconf) >= sconf for c in HIVE_COLORS)

    def spawn_visible(self, f):
        H, W = f.shape[:2]
        area = self.sub(f, 0, 0, W, H // 4)
        sconf = W ** 2 // 3200
        return any(count_blocks(area, _rgb(c), 5, limit=sconf) >= sconf for c in SPAWN_COLORS)

    def at_hive_colhey(self, f):
        W = f.shape[1]
        return find(self.sub(f, W // 2 - 150, self.oy(f) + 40, 350, 60), template("colhey"), 5) is not None

    def confirm_at_hive(self, f):
        W = f.shape[1]
        area = self.sub(f, W // 2 - 200, self.oy(f), 400, 125)
        return (find(area, template("makehoney"), 2) is not None
                or find(area, template("collectpollen"), 2) is not None)

    def make_honey(self, f):
        W = f.shape[1]
        return find(self.sub(f, W // 2 - 200, self.oy(f) + 36, 400, 120), template("makehoney"), 2) is not None

    def e_prompt(self, f):
        W = f.shape[1]
        return find(self.sub(f, W // 2 - 200, self.oy(f) + 36, 400, 120), template("e_button"), 2) is not None

    def e_button_high(self, f):
        """nm_imgSearch("e_button.png", 30, "high")"""
        H, W = f.shape[:2]
        return find(self.sub(f, 0, 0, W, H // 2), template("e_button_file"), 30) is not None

    def cannon(self, f):
        W = f.shape[1]
        return find(self.sub(f, W // 2 - 200, self.oy(f), 400, 125), template("cannon"), 2) is not None

    def balloon(self, f):
        H, W = f.shape[:2]
        oy = self.oy(f)
        area = self.sub(f, W // 2, H - oy - 36 - 400, W // 2, 400 + oy)
        return find(area, template("hiveballoon"), 40) is not None

    def sprinkler_jump(self, f):
        """'standing' = sauté trop haut, 'thisclose' = pas assez, None = OK."""
        H, W = f.shape[:2]
        area = self.sub(f, W - 356, H - 326, 340, 300)
        if find(area, template("standing"), 20):
            return "standing"
        if find(area, template("thisclose"), 20):
            return "thisclose"
        return None

    def bag_natro(self, f):
        W = f.shape[1]
        x, y = W // 2 + 59 + 3, self.oy(f) + 6
        if y >= f.shape[0] or x >= W:
            return None
        r, g, b = (int(v) for v in f[y, x, :3])
        return natro_bag_percent((r << 16) | (g << 8) | b)
