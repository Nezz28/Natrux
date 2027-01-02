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


DEFAULT_OY = 22          # offsetY mesuré sous Sober, le même en 720p et en 1080p


def _rgb(c):
    return ((c >> 16) & 255, (c >> 8) & 255, c & 255)


_NATRO_ZIP = None


def _natro_image(name):
    """Images de Natro (natro/images/natro.zip, voir tools/extract_natro_images.py)."""
    global _NATRO_ZIP
    import io
    import zipfile
    if _NATRO_ZIP is None:
        _NATRO_ZIP = zipfile.ZipFile(os.path.join(IMG_DIR, "natro.zip"))
        _NATRO_ZIP.lower = {n.lower(): n for n in _NATRO_ZIP.namelist()}
    real = _NATRO_ZIP.lower.get((name + ".png").lower(), name + ".png")   # Natro mélange les majuscules
    return Image.open(io.BytesIO(_NATRO_ZIP.read(real)))


class Template:
    def __init__(self, name, im=None):
        if im is None and name.startswith("natro/"):
            im = _natro_image(name[len("natro/"):])
        if im is None:
            im = Image.open(os.path.join(IMG_DIR, name + ".png"))
        im = im.convert("RGBA")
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


def template_scaled(name, scale):
    """Modèle agrandi (l'interface de Roblox est plus grande sous Sober que sous Windows)."""
    key = (name, round(scale, 2))
    if key not in _TEMPLATES:
        if name.startswith("natro/"):           # image de natro.zip
            im = _natro_image(name[len("natro/"):]).convert("RGBA")
        else:
            im = Image.open(os.path.join(IMG_DIR, name + ".png")).convert("RGBA")
        if key[1] != 1:
            # alpha prémultiplié : sinon les bords du modèle se mélangent au noir des pixels
            # transparents et ne ressemblent plus à rien (texte blanc → gris)
            im = im.convert("RGBa").resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))),
                                           Image.BILINEAR).convert("RGBA")
            a = im.getchannel("A").point(lambda v: 255 if v >= 200 else 0)
            im.putalpha(a)
        _TEMPLATES[key] = Template(name, im)
    return _TEMPLATES[key]


def find_any_scale(hay, name, variation, scales=(1, 1.25, 1.5, 1.75, 2)):
    for s in scales:
        pos = find(hay, template_scaled(name, s), variation)
        if pos is not None:
            return pos
    return None


# Barres de vie des monstres (nm_HealthDetection de Natro) : vert = vie, rouge foncé = dégâts
HP_GREEN = (0x1f, 0xe7, 0x44)
HP_RED = (0x6b, 0x13, 0x1a)


def health_bars(f, right_half=False, tol=18):
    """Barres de vie à l'écran → liste de pourcentages (100.0 = pas encore touché)."""
    H, W = f.shape[:2]
    x0 = W // 2 if right_half else 0
    a = f[:, x0:, :3].astype(np.int16)
    g = np.all(np.abs(a - np.array(HP_GREEN, dtype=np.int16)) <= tol, axis=2)
    r = np.all(np.abs(a - np.array(HP_RED, dtype=np.int16)) <= tol, axis=2)
    m = g | r
    if H < 4 or not m.any():
        return []
    v = m[:-3] & m[1:-2] & m[2:-1] & m[3:]          # au moins 4 pixels de haut, comme Natro
    gv = g[:-3] & g[1:-2] & g[2:-1] & g[3:]
    minw = max(8, W // 160)
    bars, seen = [], []
    for y in np.nonzero(v.any(axis=1))[0]:
        row = v[y].astype(np.int8)
        d = np.diff(np.concatenate(([0], row, [0])))
        for xs, xe in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
            if not minw <= xe - xs <= W // 3:
                continue
            # même barre que sur une ligne juste au-dessus ?
            same = [i for i, (sx, sy) in enumerate(seen) if abs(xs - sx) <= 3 and 0 < y - sy <= 12]
            if same:
                seen[same[0]] = (seen[same[0]][0], y)
                continue
            seen.append((int(xs), int(y)))
            green = int(gv[y, xs:xe].sum())
            bars.append(round(100.0 * green / int(xe - xs), 2))
            if len(bars) > 100:
                return bars
    return bars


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

    def top_area(self, top, h):
        """Bande de l'écran sous la barre du haut (buffs), sans convertir toute l'image."""
        if not self.available():
            return None
        with self._lock:
            t = time.monotonic()
            img = self.screen.grab()
            self.last_grab_s = time.monotonic() - t
        if img is None:
            return None
        reg = self.region()
        x1, y1 = (reg[0], reg[1]) if reg else (0, 0)
        x2 = reg[2] if reg else img.width
        if self.offset_y is None:
            full = img.crop(tuple(reg)) if reg else img
            self.oy(np.asarray(full.convert("RGB")).astype(np.int16))
        y = y1 + self.oy(None) + top
        return np.asarray(img.crop((x1, y, x2, y + h)).convert("RGB")).astype(np.int16)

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

    def pollen_label(self, f):
        """Hauteur du mot « Pollen » de la barre du haut, ou None. L'image de Natro colle aussi sur une
        zone sombre unie : on veut un texte foncé sur une étiquette plus claire, à sa place. Le fond
        de l'étiquette est à moitié transparent, sa clarté dépend donc de ce qu'il y a derrière."""
        area = self.sub(f, f.shape[1] // 2, 0, 60, 100)
        # toppollen2 : depuis mi-décembre 2026, Roblox dessine le mot un pixel plus loin par endroits
        # (les deux « l », le « n ») et le modèle de Natro ne collait plus : la macro attendait le
        # chargement du jeu sans fin. Les deux ont le haut du « P » à la même hauteur.
        for name in ("toppollen", "toppollen2"):
            tpl = template(name)
            for variation in (20, 50):
                pos = find(area, tpl, variation)
                if pos is None or pos[1] < 14 or not 4 <= pos[0] <= 14:
                    continue
                box = area[pos[1]:pos[1] + tpl.h, pos[0]:pos[0] + tpl.w, :3].mean(axis=2)
                if float(np.percentile(box, 90) - np.percentile(box, 5)) >= 80:
                    return pos[1]
        return self._pollen_ocr(f)

    def _pollen_ocr(self, f):
        """Secours si Roblox change encore le rendu du texte : on lit « Pollen » (au plus toutes les
        2 s : oy() le redemande à chaque image tant qu'il ne l'a pas trouvé). Le texte foncé seul, en
        noir sur blanc : avec le fond de l'étiquette (à moitié transparent), Tesseract lit n'importe quoi."""
        now = time.monotonic()
        if now - getattr(self, "_pollen_ocr_t", -9.0) < 2:
            return None
        self._pollen_ocr_t = now
        from .report import ocr_available, ocr_words
        if not ocr_available():
            return None
        W = f.shape[1]
        area = self.sub(f, W // 2 - 10, 0, 80, 100)
        bw = np.where(area[:, :, :3].mean(axis=2) < 70, 0, 255).astype("uint8")
        try:
            words = ocr_words(Image.fromarray(bw), 11)
        except Exception:  # noqa: BLE001
            return None
        for text, x, y, w, h in words:
            # haut du mot = haut des « l », un pixel au-dessus du « P » (la hauteur que rend le modèle)
            if "pollen" in text.lower() and 4 <= x <= 30 and y >= 13:
                return y + 1
        return None

    def oy(self, f):
        """offsetY de Natro : position de la barre du haut (icône pollen). Presque toutes les lectures
        en dépendent (sac, buffs, Haste, boutons…). On ne retient la valeur que si le mot « Pollen »
        est vraiment là : un écran noir ou rougi (coup reçu) au premier essai donnait 0 pour toute la
        session, donc tout était lu 22 px trop haut. En attendant : la valeur habituelle sous Sober."""
        if self.offset_y is None and f is not None:
            y = self.pollen_label(f)
            if y is not None:
                self.offset_y = y - 14
        return DEFAULT_OY if self.offset_y is None else self.offset_y

    def in_game(self, f):
        """Bee Swarm chargé : le mot « Pollen » de la barre du haut est affiché. On ne regarde plus la
        clarté des étiquettes : devant une ruche sombre elles s'assombrissent, et la macro attendait
        le chargement alors qu'on était déjà dans le jeu."""
        return self.pollen_label(f) is not None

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

    def hive_cells(self, f):
        """Part de l'écran (9 à 65 % de la hauteur) où le jaune des ruches est mêlé à autre chose : des
        alvéoles avec leurs abeilles. honeycomb() comptait tout le jaune : le bois doré d'une ruche, tout
        près de la caméra, donnait 50 % en tournant le dos aux ruches (27 décembre 2026). Vraies vues :
        17 à 24 % face à sa ruche, 0 à 4 % dos à elle."""
        H = f.shape[0]
        a = f[int(H * 0.09):int(H * 0.65), :, :3]
        r, g, b = a[..., 0], a[..., 1], a[..., 2]
        m = (r > 150) & (g > 90) & (g < 215) & (b < 90) & (r - g > 25) & (r - b > 110)
        n = max(4, H // 27)
        h, w = m.shape[0] // n * n, m.shape[1] // n * n
        q = m[:h, :w].reshape(h // n, n, w // n, n).mean(axis=(1, 3))
        return float(((q > 0.12) & (q < 0.85)).mean())

    def esc_menu(self, f):
        """Menu Échap de Roblox ouvert ? Grand panneau sombre au centre, côtés moins sombres
        (pour ne pas confondre avec un écran de chargement noir)."""
        H, W = f.shape[:2]

        def dark(x0, x1):
            p = f[int(H * .30):int(H * .78), int(W * x0):int(W * x1), :3]
            return float((p.max(axis=2) < 70).mean())
        return dark(.20, .80) > 0.9 and min(dark(0, .15), dark(.85, 1)) < 0.85

    def sprinklers(self, f, reach=0.35):
        """Supreme Saturators visibles à moins de `reach` (part de l'écran) du centre, du plus
        proche au plus loin : [(x, y, top)]. Même couleur et même bloc que nm_LocateSprinkler de
        Natro (bleu cyan 0x01D8FF, 11x13 px à 1080p), mais on regarde aussi la forme : plus gros
        qu'un saturator = bulle, ballon ou ruche cyan, ignoré. `top` : le pot jaune du saturator
        est bien visible juste au-dessus. Seul le milieu de l'écran est lu (rapide en 1080p)."""
        H, W = f.shape[:2]
        x0, x1 = int(W * (0.5 - reach)), int(W * (0.5 + reach))
        y0, y1 = max(int(H * (0.5 - reach)), self.oy(f) + 75), int(H * (0.5 + reach))
        a = f[y0:y1, x0:x1, :3]
        m = (a[..., 0] <= 51) & (a[..., 1] >= 166) & (a[..., 2] >= 205)
        if not m.any():
            return []
        k = H / 1080
        bw, bh = max(3, round(11 * k)), max(3, round(13 * k))
        ii = np.pad(m.cumsum(0, dtype=np.int32).cumsum(1, dtype=np.int32), ((1, 0), (1, 0)))
        full = (ii[bh:, bw:] - ii[:-bh, bw:] - ii[bh:, :-bw] + ii[:-bh, :-bw]) == bw * bh
        ys, xs = np.nonzero(full)
        # blocs voisins regroupés (grille de la taille d'un bloc) : un groupe = un objet
        cells = {}
        for cell, x, y in zip(zip((ys // bh).tolist(), (xs // bw).tolist()), xs.tolist(), ys.tolist()):
            c = cells.get(cell)
            if c is None:
                cells[cell] = [x, y, x, y]
            else:
                c[0], c[1], c[2], c[3] = min(c[0], x), min(c[1], y), max(c[2], x), max(c[3], y)
        out = []
        while cells:
            cell, box = cells.popitem()
            todo = [cell]
            while todo:
                cy, cx = todo.pop()
                for n in ((cy + dy, cx + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                    c = cells.pop(n, None)
                    if c is not None:
                        box = [min(box[0], c[0]), min(box[1], c[1]), max(box[2], c[2]), max(box[3], c[3])]
                        todo.append(n)
            bx0, by0, bx1, by1 = box[0] + x0, box[1] + y0, box[2] + x0 + bw, box[3] + y0 + bh
            if bx1 - bx0 > 130 * k or by1 - by0 > 150 * k:
                continue
            out.append(((bx0 + bx1) / 2, (by0 + by1) / 2, self._saturator_top(f, bx0, by0, bx1, k)))
        return sorted(out, key=lambda c: (c[0] / W - 0.5) ** 2 + (c[1] / H - 0.5) ** 2)

    @staticmethod
    def _saturator_top(f, x0, y0, x1, k):
        """Pot jaune pâle au-dessus du corps bleu, même à l'ombre (couleurs relatives)."""
        a = f[max(int(y0 - 45 * k), 0):max(int(y0), 0), max(int(x0 - 8 * k), 0):int(x1 + 8 * k), :3]
        if not a.size:
            return False
        r, g, b = (a[..., i].astype(np.float32) for i in range(3))
        yellow = (r > 35) & (r > 0.72 * g) & (r < 1.35 * g) & (b < 0.88 * np.minimum(r, g))
        return float(yellow.mean()) > 0.2

    def at_hive(self, f):
        """À sa ruche : texte de Natro (Windows) OU bouton « Make Honey » / « Collect Pollen »."""
        return self.at_hive_colhey(f) or self.confirm_at_hive(f)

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

    def e_label(self, f):
        """Pixels blancs du texte à droite du bouton E (« Talk to Bee Bear », « Leave Shop »…), ou None.
        Le bandeau est centré : son bord droit est aussi loin du milieu que le bord gauche du E."""
        W, oy = f.shape[1], self.oy(f)
        pos = find(self.sub(f, W // 2 - 200, oy + 36, 400, 120), template("e_button"), 2)
        if pos is None:
            return None
        x, y = W // 2 - 200 + pos[0] + 68, oy + 36 + pos[1]
        a = self.sub(f, x, y, max(W - 2 * x + 68, 120), 60)[..., :3]
        return a.min(axis=2) > 200

    def e_text(self, f):
        """Texte écrit à droite du bouton E, en minuscules ("" sans bouton, sans texte ou sans tesseract)."""
        from .report import ocr_text
        m = self.e_label(f)
        if m is None or not m.any():
            return ""
        img = np.pad(np.where(m, 0, 255).astype("uint8"), 12, constant_values=255)
        return " ".join(ocr_text(Image.fromarray(img), 7).lower().split())

    def dialogue(self, f):
        """Bulle bleue d'un personnage (« Click to continue ») : endroit où cliquer, ou None. L'image et la
        zone de Natro, et en plus un cadre bleu foncé large : l'image seule est toute petite."""
        H, W = f.shape[:2]
        t, top = template("quests/dialog"), 2 * H // 3
        pos = find(self.sub(f, W // 2 - 50, top, 100, H // 3), t, 10, last=True)
        if pos is None:
            return None
        dark = np.abs(f[top:, W // 4:3 * W // 4, :3].astype(int) - t.pc.min(axis=0)).max(axis=2) <= 12
        if int((dark.sum(axis=1) > 200).sum()) < 20:
            return None
        return W // 2, top + pos[1] - 15

    def cooldown_banner(self, f):
        """Bandeau rouge « Use the … (58:27) » : on est au bon endroit, mais ce n'est pas encore prêt."""
        a = self.sub(f, f.shape[1] // 2 - 60, self.oy(f) + 42, 120, 8)[..., :3].astype(int)
        red = (a[..., 0] > 140) & (a[..., 1] < 85) & (a[..., 2] < 85)
        return bool(red.size) and red.mean() > 0.8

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


def _longest_run(idx, gap=3):
    """Plus longue suite d'indices consécutifs (trous de `gap` tolérés) → (début, fin) ou None."""
    if idx.size == 0:
        return None
    best, start, prev = None, idx[0], idx[0]
    for v in list(idx[1:]) + [None]:
        if v is None or v - prev > gap:
            if best is None or prev - start > best[1] - best[0]:
                best = (start, prev)
            if v is None:
                break
            start = v
        prev = v
    return best


def roblox_error_dialog(f):
    """Fenêtre d'erreur de Roblox (Disconnected, kick AFK…) : boîte gris foncé (57, 59, 61) au
    milieu de l'écran avec un bouton blanc (« Reconnect ») en bas. Par les couleurs, sans OCR."""
    H, W = f.shape[:2]
    x0, x1, y0, y1 = int(W * 0.2), int(W * 0.8), int(H * 0.12), int(H * 0.88)
    a = f[y0:y1, x0:x1, :3].astype(np.int16)
    grey = (np.abs(a[..., 0] - 57) <= 5) & (np.abs(a[..., 1] - 59) <= 5) & (np.abs(a[..., 2] - 61) <= 5)
    r = _longest_run(np.nonzero(grey.sum(1) >= W * 0.05)[0], gap=int(H * 0.08))
    if r is None:
        return False
    ry0, ry1 = r
    bh = ry1 - ry0 + 1
    c = _longest_run(np.nonzero(grey[ry0:ry1 + 1].sum(0) >= bh * 0.35)[0])
    if c is None:
        return False
    cx0, cx1 = c
    bw = cx1 - cx0 + 1
    # taille fixe en pixels (~400 x 385) : pas plus grande sur un grand écran
    if bh < min(H * 0.15, 108) or bw < min(W * 0.18, 230):
        return False
    if grey[ry0:ry1 + 1, cx0:cx1 + 1].mean() < 0.5:
        return False
    low = a[ry0 + bh // 2:ry1 + 1, cx0:cx1 + 1]
    white = (low >= 235).all(axis=2)
    return int(white.sum()) >= bw * bh * 0.02


def help_button(x, y, W, oy, H=None):
    """(x, y) est-il sur le « ? » rouge du jeu, en haut à droite (il ouvre le tutoriel), ou sur le
    bouton de l'événement collé au bord droit (Beesmas : pain d'épices + compte à rebours) ?"""
    return (W - 130 <= x <= W - 25 and oy + 60 <= y <= oy + 145) or event_button(x, y, W, oy, H)


def event_button(x, y, W, oy, H=None):
    """Bouton de l'événement au bord droit de l'écran (Beesmas 2026, serveur de test : x W-116..W-7,
    y oy+406..oy+489 en 1080p). Il ouvre un grand menu : on ne clique jamais dessus. On ne sait pas
    encore s'il suit le haut ou le milieu de l'écran, alors on garde les deux zones."""
    if x < W - 125:
        return False
    if oy + 395 <= y <= oy + 500:
        return True
    return H is not None and H // 2 - 125 <= y <= H // 2 - 20


def bee_card_close(f, oy=22):
    """Fenêtre restée ouverte après un clic perdu (infos d'une abeille, tutoriel) : position de sa croix,
    ou None. La croix est un carré rouge (224, 62, 52) avec un X, collé à gauche de la barre du titre,
    jaune (abeille) ou bleue (tutoriel). On cherche, ligne par ligne, un bout de rouge suivi tout de
    suite d'une longue bande de cette couleur, puis on vérifie que c'est bien un carré droit : le « ? »
    rond devant une ruche jaune et le bouton « Discard » d'un sticker (allongé) y ressemblaient."""
    if f is None:
        return None
    a = np.asarray(f)[..., :3]
    H, W = a.shape[:2]
    top = a[: int(H * 0.7)].astype(np.int16)
    r, g, b = top[..., 0], top[..., 1], top[..., 2]
    red = (np.abs(r - 224) <= 30) & (np.abs(g - 62) <= 32) & (np.abs(b - 52) <= 32)
    yellow = (r >= 200) & (g >= 170) & (b <= 150) & (r - b >= 90)
    blue = (b >= 170) & (b - r >= 100) & (b - g >= 60)
    hits = {0: [], 1: []}
    for y in np.nonzero(red.sum(axis=1) >= 10)[0]:
        row = red[y].astype(np.int8)
        d = np.diff(np.concatenate(([0], row, [0])))
        starts, ends = np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]
        for x0, x1 in zip(starts, ends):
            if not 4 <= x1 - x0 <= 80:
                continue
            for k, bar in enumerate((yellow, blue)):
                seg = bar[y, x1 + 1:min(x1 + 1 + 80, W)]
                # la barre du titre : jaune ou bleue juste après le carré, même quand de grosses
                # lettres noires la remplissent (nouvelle fiche d'abeille de Beesmas)
                if seg.size >= 40 and seg[:8].sum() >= 3 and seg[:60].mean() >= 0.3:
                    hits[k].append((int(y), int(x1)))
    from collections import Counter
    for found in hits.values():
        if len(found) < 12:
            continue
        # bord droit bien vertical : le même sur presque toutes les lignes, du haut en bas
        x1 = Counter(h[1] for h in found).most_common(1)[0][0]
        ys = sorted(h[0] for h in found if abs(h[1] - x1) <= 2)
        if len(ys) < 12:
            continue
        y0, y1 = ys[0], ys[-1] + 1
        side = y1 - y0
        if not 14 <= side <= 80 or len(ys) < 0.8 * side:
            continue
        # bord gauche vertical aussi, et à peu près aussi large que haut
        box = red[y0:y1, max(x1 - 110, 0):x1]
        lefts = box.shape[1] - np.array([_run_left(line) for line in box])
        left = int(np.median(lefts))
        if np.mean(np.abs(lefts - left) <= 2) < 0.75 or not 0.7 <= (box.shape[1] - left) / side <= 1.4:
            continue
        x, y = x1 - (box.shape[1] - left) // 2, (y0 + y1) // 2
        if not help_button(x, y, W, oy):
            return int(x), int(y)
    return None


def _run_left(line, gap=26):
    """Jusqu'où va le rouge vers la gauche depuis le bord droit, en sautant les traits du X."""
    xs = np.nonzero(line)[0][::-1]
    last = len(line)
    for x in xs:
        if last - x > gap:
            break
        last = x
    return len(line) - last

