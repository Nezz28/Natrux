"""Nourrir les abeilles (quêtes « Feed … » de Bucko, Riley, Black Bear…), comme nm_Feed de Natro :
reset à la ruche, inventaire, on cherche l'objet (nm_InventorySearch), on le glisse sur une
abeille au milieu de l'écran, puis dans la fenêtre « Feed » on tape 100 et on valide.
Mêmes images que Natro (inventory/<Objet>, inventory/item, general/feed, general/itemmenu)."""
from .inputs import BTN_LEFT, code_of
from .vision import find, template

MENU_X = {"itemmenu": 30, "questlog": 85, "beemenu": 140}
# nom dans la quête → image de l'inventaire de Natro
ITEMS = {"Blueberry": "Blueberry", "Blueberries": "Blueberry", "Strawberry": "Strawberry",
         "Strawberries": "Strawberry", "Treat": "Treat", "Treats": "Treat", "Pineapple": "Pineapple",
         "Pineapples": "Pineapple", "Sunflower Seed": "SunflowerSeed", "Sunflower Seeds": "SunflowerSeed"}
FEED_AMOUNT = 100      # Natro donne 100 ; Natrux donne ce qu'il manque à la quête (lu sur la barre)
# nom affiché dans l'inventaire (lu par tesseract quand l'image de Natro ne colle pas, sous Sober)
DISPLAY = {"SunflowerSeed": "Sunflower Seed"}


_titles_last = (None, 0, [])


def _titles(e, f, top):
    """Gros mots de la liste (titres des objets) lus par tesseract. On s'arrête avant la barre de
    défilement (x = 306) : lue comme un « | » collé au titre, elle faisait rater des objets."""
    global _titles_last
    if _titles_last[0] is f and _titles_last[1] == top:
        return _titles_last[2]
    from . import report
    if not report.ocr_available():
        return []
    from PIL import Image
    area = e.vision.sub(f, 90, top, 215, f.shape[0] - top).clip(0, 255).astype("uint8")
    out = [w for w in report.ocr_words(Image.fromarray(area), 11)
           if w[4] >= 15 and any(ch.isalnum() for ch in w[0])]
    _titles_last = (f, top, out)
    return out


def locate_item(e, f, item, top):
    """Ordonnée (y) de l'objet dans la colonne de l'inventaire (sous `top`), ou None.
    D'abord l'image de Natro ; sinon le titre de l'objet lu par tesseract (sous Sober les
    lignes de l'inventaire sont plus grandes et l'image de Natro ne correspond plus)."""
    H = f.shape[0]
    area = e.vision.sub(f, 0, top, 306, H - top)
    try:
        pos = find(area, _t(f"inventory/{item}"), 10)
    except (KeyError, OSError):                         # pas d'image de Natro pour cet objet
        pos = None
    if pos is not None:
        return top + pos[1] + 40
    titles = _titles(e, f, top)
    want = DISPLAY.get(item, item).lower()
    parts = want.split()

    def same(a, b):
        a, b = a.lower().strip(" .,:"), b.lower()
        return a == b or a.rstrip("s") == b or a == b + "s"

    for w in titles:
        if not same(w[0], parts[0]):
            continue
        cy = w[2] + w[4] // 2
        row = sorted((v for v in titles if abs((v[2] + v[4] // 2) - cy) <= 14 and v[1] >= w[1]),
                     key=lambda v: v[1])
        # le titre commence par ce mot (rien avant lui sur la ligne) et a les mêmes mots ensuite
        before = [v for v in titles if abs((v[2] + v[4] // 2) - cy) <= 14 and v[1] < w[1]]
        if before or len(row) != len(parts) or not all(same(v[0], p) for v, p in zip(row, parts)):
            continue
        return top + cy + 18                            # l'icône, un peu sous le titre
    return None


def _t(name):
    return template("natro/" + name)


def _geo(e):
    f = e.frame()
    if f is None:
        return None, 0, 0, 0
    H, W = f.shape[:2]
    return f, W, H, e.quests.oy(f)


def menu_open(e, tab):
    f, W, H, oy = _geo(e)
    return f is not None and find(e.vision.sub(f, 0, oy + 72, 350, 80), _t(f"general/{tab}"), 2) is not None


def open_menu(e, tab):
    """nm_OpenMenu(tab) : clic sur l'icône en haut à gauche jusqu'à voir l'onglet ouvert."""
    for _ in range(10):
        f, W, H, oy = _geo(e)
        if f is None:
            return False
        if find(e.vision.sub(f, 0, oy + 72, 350, 80), _t(f"general/{tab}"), 2) is not None:
            return True
        e.click_at(MENU_X[tab], oy + 120)
        e.mouse_move(350, oy + 100)
        e.wait(0.5)
    return False


def close_menu(e, tab):
    for _ in range(10):
        if not menu_open(e, tab):
            return
        f, W, H, oy = _geo(e)
        e.click_at(MENU_X[tab], oy + 120)
        e.mouse_move(350, oy + 100)
        e.wait(0.5)


ROW = 90                                      # hauteur d'une ligne de l'inventaire
GRID_BOX = (47, 101)                          # case « Grid View » (Beesmas 2026) : x, y sous le haut de la liste


def _list_rows(e, f, top):
    """Lignes de la vue en liste affichées ? En grille il n'y a que des icônes, sans nom."""
    return find(e.vision.sub(f, 0, top, 306, f.shape[0] - top), _t("inventory/item"), 6) is not None


def grid_box_ticked(e, f, top):
    """(x, y) de la case « Grid View » si elle est affichée ET cochée, sinon None. Elle est opaque : un
    carré gris foncé d'environ 18 pixels avec une coche blanche."""
    import numpy as np
    x0, y0 = GRID_BOX[0] - 16, top + GRID_BOX[1] - 16
    a = e.vision.sub(f, x0, y0, 32, 32)[:, :, :3].astype("float32").mean(2)
    if a.shape != (32, 32):
        return None
    ys, xs = np.nonzero(abs(a - 80) <= 6)
    if len(ys) < 110:
        return None
    left, right, up, down = xs.min(), xs.max(), ys.min(), ys.max()
    if not (11 <= right - left <= 19 and 11 <= down - up <= 19):
        return None
    if not 12 <= int((a[up:down + 1, left:right + 1] > 200).sum()) <= 70:
        return None                                          # pas de coche : déjà en liste
    return x0 + int(left + right) // 2, y0 + int(up + down) // 2


def list_view(e):
    """Repasse l'inventaire en liste si « Grid View » est coché : Natrux reconnaît les objets à leur
    nom, et la grille ne montre que des icônes. False si la liste n'apparaît pas."""
    scrolled = clicked = 0
    for k in range(60):
        f, W, H, oy = _geo(e)
        if f is None:
            return False
        top = oy + 150
        if _list_rows(e, f, top):
            if clicked:
                e.log("Inventory: « Grid View » was on. Natrux switched back to the list, where it can read names.")
            return True
        box = grid_box_ticked(e, f, top)
        if box and clicked < 3:
            e.click_at(*box)
            e.mouse_move(350, oy + 100)
            clicked += 1
            e.wait(0.4)
        elif not box and k >= 5 and scrolled < 2:            # la case est tout en haut de la liste
            e.scroll_at(30, top + 50, 100, pause=0)
            e.mouse_move(350, oy + 100)
            scrolled += 1
            e.wait(0.4)
        else:
            e.wait(0.1)
    e.log("[!] Inventory: the list isn't showing. Untick « Grid View » at the top of the inventory: "
          "Natrux finds items by their name.")
    e.debug_shot("inventory")
    return False


def scrollbar(e, f, top):
    """(début de la piste, fin, début du curseur, fin) de la barre de défilement de l'inventaire, en y,
    ou None. Elle est translucide : on la compare à sa bordure (x = 320-321), qui a le même décor
    derrière elle. La piste est un peu plus claire que la bordure, le curseur bien plus."""
    import numpy as np
    y0 = top - 2
    s = e.vision.sub(f, 306, y0, 16, f.shape[0] - y0)[:, :, :3].astype("float32").mean(2)
    if s.shape[1] < 16:
        return None
    d = np.median(s[:, 3:11], axis=1) - s[:, 14:16].mean(1)

    def run(ok, gap):
        """Plus longue suite de lignes vraies, en tolérant des trous de `gap` lignes."""
        best, start, last = (0, 0), None, None
        for y in np.nonzero(ok)[0]:
            if start is None or y - last > gap + 1:
                start = y
            last = y
            if last + 1 - start > best[1] - best[0]:
                best = (int(start), int(last) + 1)
        return best

    a, b = run((d > 15) & (d < 110), 14)
    if a > 20 or b - a < 250:
        return None
    c, g = run(d[:b] > 50, 4)
    if g - c < 12 or g - c > (b - a) * 0.9:
        return None
    return y0, y0 + max(b - 6, g), y0 + c, y0 + g       # tout en bas, il reste 6 pixels sous le curseur


class _Inventory:
    """Défilement de l'inventaire ouvert. La barre de défilement dit où on en est : `offset`, en
    pixels depuis le haut de la liste."""
    notch = 100.0                             # pixels par cran de molette, mesuré en défilant

    def __init__(self, e, item, word=""):
        self.e, self.item = e, item
        self.word = word.lower()              # mot commun aux objets rangés avec lui (« planter »)
        self.page = self.end = 0              # hauteur affichée, plus grand décalage possible

    def view(self):
        """(image, haut de la liste), une fois l'inventaire bien affiché, ou (None, 0)."""
        for _ in range(40):
            f, W, H, oy = _geo(self.e)
            if f is None:
                break
            top = oy + 150
            if _list_rows(self.e, f, top):
                return f, top
            self.e.wait(0.1)
        return None, 0

    def offset(self, f=None, top=0):
        if f is None:
            f, top = self.view()
        bar = None if f is None else scrollbar(self.e, f, top)
        if bar is None:
            return None
        a, b, c, d = bar
        self.page = b - a
        self.end = max(self.page * (self.page / (d - c) - 1), 1)
        return min(max((c - a) / max(self.page - (d - c), 1), 0), 1) * self.end

    def settle(self):
        """Position, une fois la liste arrêtée."""
        self.e.wait(0.12)
        last = self.offset()
        for _ in range(10):
            self.e.wait(0.05)
            now = self.offset()
            if now is not None and now == last:
                break
            last = now
        return last

    def go(self, target):
        """Va à cette position (à un demi-cran près), en vérifiant sur la barre. Renvoie la position."""
        cur = self.offset()
        stuck = 0
        for _ in range(8):
            if cur is None:
                return None
            target = min(max(target, 0), self.end)
            n = round((target - cur) / self.notch)
            if n == 0:
                break
            f, top = self.view()
            self.e.scroll_at(30, top + 50, -n, pause=0)
            new = self.settle()
            if new is None:
                return None
            moved = (new - cur) / n
            if abs(n) >= 3 and moved > 0 and 5 < new < self.end - 5:
                _Inventory.notch = min(max(moved, 30.0), 300.0)
            stuck = stuck + 1 if abs(new - cur) < 3 else 0
            cur = new
            if stuck >= 2 or (stuck and not 5 < cur < self.end - 5):
                break                         # ne bouge plus (une fois peut être un cran perdu)
        return cur

    def look(self):
        """Hauteur de l'objet s'il est affiché, ramené à l'écran s'il est coupé en bas ou en haut (on
        l'attrapait hors de la liste, et rien n'était posé)."""
        for _ in range(4):
            f, top = self.view()
            y = None if f is None else locate_item(self.e, f, self.item, top)
            if y is None:
                return None
            at = self.offset(f, top)
            if at is None:
                return y if y <= f.shape[0] * 0.86 else None
            self.at = at + y - top            # sa place dans la liste
            low = y > top + self.page - ROW * 0.6
            if low and at < self.end - 5:
                self.go(at + self.page / 2)
                continue
            if abs((self.offset() or 0) - at) < 3:
                return y                      # la liste n'a pas bougé pendant la lecture
        return None

    def scan(self, start, way):
        """Parcourt la liste page par page depuis `start` (way : 1 vers le bas, -1 vers le haut),
        jusqu'à l'objet, au bout de la liste, ou après le groupe d'objets de `word`."""
        cur = self.go(start)
        seen = False
        for _ in range(60):
            if cur is None:
                return None
            y = self.look()
            if y is not None:
                return y
            if self.word:
                f, top = self.view()
                words = [] if f is None else _titles(self.e, f, top)
                if any(w[0].lower().strip(" .,:") == self.word for w in words):
                    seen = True
                elif seen and len(words) >= 4:
                    return None
            if (cur >= self.end - 5) if way > 0 else (cur <= 5):
                return None
            new = self.go(cur + way * (self.page - 2 * ROW))
            if new is not None and abs(new - cur) < 3:
                return None
            cur = new
        return None

    def slowly(self, max_scrolls):
        """Barre illisible : comme Natro, tout en haut puis on descend peu à peu."""
        f, top = self.view()
        for i in range(max_scrolls):
            y = None if f is None else locate_item(self.e, f, self.item, top)
            if y is not None and y <= f.shape[0] * 0.86:
                return y
            self.e.scroll_at(30, top + 50, 100 if i == 0 else -1)
            self.e.wait(0.4)
            f, top = self.view()
            if f is None:
                return None
        return None


def inventory_search(e, item, max_scrolls=70, group=(), word=""):
    """nm_InventorySearch : ouvre l'inventaire et cherche l'objet. Natrux retient où il l'a trouvé et y
    retourne d'un coup la fois suivante ; sinon il parcourt la liste page par page. `group` et `word` :
    objets rangés à côté et mot commun de leurs noms (les planteurs) ; on commence près d'eux (ou par
    le bas de la liste, où ils sont), et on s'arrête quand ils ont tous été vus.
    Renvoie (x, y) où attraper l'objet, ou None."""
    if not open_menu(e, "itemmenu"):
        e.log("[!] Couldn't open the inventory.")
        return None
    if not list_view(e):
        return None
    inv = _Inventory(e, item, word)
    f, _top = inv.view()
    if f is None:
        return None
    H = f.shape[0]
    y = inv.look()                                           # déjà sous les yeux ?
    if y is None and inv.offset() is None:
        y = inv.slowly(max_scrolls)
        return None if y is None else (30, y)
    known = e.cfg.setdefault("inventory_at", {}).setdefault(str(H), {})
    if y is None and item in known:
        inv.go(known[item] - inv.page / 2)
        y = inv.look()
    if y is None:
        near = sorted(known[g] for g in (*group, item) if g in known)
        start = near[len(near) // 2] - inv.page / 2 if near else inv.end if word else 0
        # deux passages décalés d'une demi-page : un nom mal lu une fois l'est rarement deux
        for shift in (0, inv.page / 2):
            begin = min(max(start - shift, 0), inv.end)
            y = inv.scan(begin, 1) if begin < inv.end - 5 else None
            if y is None and begin > 5:
                y = inv.scan(begin, -1)
            if y is not None:
                break
            if not near and not word:
                start = inv.page                             # 2e passage, décalé
    if y is None:
        return None                                          # on garde la mémoire : il peut être posé
    at = round(getattr(inv, "at", 0))
    if at and abs(known.get(item, -999) - at) > 20:
        known[item] = at
        try:
            e.save_cfg()
        except Exception:  # noqa: BLE001
            pass
    return 30, y


def drag(e, x0, y0, x1, y1, steps=12):
    e.mouse_move(x0, y0)
    e.wait(0.1)
    e.kb.down(BTN_LEFT)
    try:
        e.wait(0.1)
        for k in range(1, steps + 1):
            e.mouse_move(x0 + (x1 - x0) * k // steps, y0 + (y1 - y0) * k // steps)
            e.wait(0.02)
        e.wait(0.1)
    finally:
        e.kb.up(BTN_LEFT)


def type_number(e, n, shift=False):
    """Tape le nombre. Sur un clavier AZERTY les chiffres sont en Maj (sinon « & é " … »)."""
    sh = code_of("KEY_LEFTSHIFT")
    if shift:
        e.kb.down(sh)
    try:
        for ch in str(n):
            e.kb.tap(code_of(f"KEY_{ch}"))
            e.wait(0.05)
    finally:
        if shift:
            e.kb.up(sh)


def _desktop_layout():
    """Disposition du clavier du bureau (« fr », « us »…) : KDE (kxkbrc) puis localectl."""
    import os
    import subprocess
    try:
        with open(os.path.expanduser("~/.config/kxkbrc")) as fh:
            for line in fh:
                if line.startswith("LayoutList="):
                    lay = line.split("=", 1)[1].split(",")[0].strip()
                    if lay:
                        return lay
    except OSError:
        pass
    try:
        out = subprocess.run(["localectl", "status"], capture_output=True, text=True, timeout=5).stdout
        for line in out.splitlines():
            if "X11 Layout" in line or "VC Keymap" in line:
                lay = line.split(":", 1)[1].split(",")[0].strip()
                if lay and lay != "n/a":
                    return lay
    except (OSError, subprocess.TimeoutExpired):
        pass
    return ""


def digits_need_shift(e):
    """Faut-il Maj pour taper un chiffre ? Le jeu (Sober) suit la disposition de TON clavier, même
    dans l'écran de gamescope : AZERTY (fr, be) → oui. Réglage « digits_shift_v2 » (Settings)."""
    mode = e.cfg.get("digits_shift_v2", "auto")
    if mode in ("yes", "no"):
        return mode == "yes"
    lay = _desktop_layout().lower()
    need = lay.startswith(("fr", "be"))
    if not lay:                                           # inconnu : clavier de l'écran du jeu
        d = getattr(e.kb, "d", None)
        if d is not None:
            try:
                from Xlib import XK
                need = d.keycode_to_keysym(code_of("KEY_1") + 8, 0) != XK.string_to_keysym("1")
            except Exception:  # noqa: BLE001
                pass
    if not getattr(e, "_digits_logged", False):
        e._digits_logged = True
        e.log(f"Keyboard layout “{lay or '?'}”: digits typed " + ("with Shift." if need else "without Shift."))
    return need


def _read_box(e, x, y):
    """Nombres lus dans la case (à droite du bouton Feed), à plusieurs tailles / en négatif :
    un ensemble (vide si tesseract ne voit aucun chiffre)."""
    import io
    import subprocess
    from PIL import Image, ImageOps
    from . import report
    f = e.frame()
    if f is None or not report.ocr_available():
        return set()
    box = Image.fromarray(e.vision.sub(f, x + 60, y - 20, 200, 60).clip(0, 255).astype("uint8")).convert("L")
    reads = set()
    for k in (3, 2):
        big = box.resize((box.width * k, box.height * k), Image.LANCZOS)
        for img in (big, ImageOps.invert(big)):
            buf = io.BytesIO()
            img.save(buf, "PNG")
            try:
                out = subprocess.run(["tesseract", "stdin", "stdout", "--psm", "7", "-c",
                                      "tessedit_char_whitelist=0123456789"],
                                     input=buf.getvalue(), capture_output=True, timeout=10).stdout.decode()
            except (OSError, subprocess.TimeoutExpired):
                return reads
            digits = "".join(ch for ch in out if ch.isdigit())
            if digits:
                reads.add(digits)
    return reads


def enter_amount(e, x, y, n):
    """Clique la case, l'efface et tape n (avec Maj sur un clavier AZERTY). Renvoie (ok, lu) :
    ok est faux seulement si on lit clairement un AUTRE nombre (là on annule) ; si tesseract ne
    lit rien, on se fie à la disposition du clavier."""
    shift = digits_need_shift(e)
    e.click_at(x + 140, y + 5)
    e.wait(0.15)
    for _ in range(6):
        e.kb.tap(code_of("KEY_BACKSPACE"))
        e.wait(0.03)
    type_number(e, n, shift)
    e.wait(0.4)
    if hasattr(e, "debug_shot"):
        e.debug_shot("feed_amount")              # la fenêtre Feed avec le nombre tapé
    reads = _read_box(e, x, y)
    if reads and str(n) not in reads:
        return False, "/".join(sorted(reads))
    return True, str(n) if reads else ""


# ------------------------------------------------------------ View Hive → abeille → Use Item (Beesmas 2026)
# Mesuré en 1920×1080 sur le serveur de test. Plus d'inventaire à faire défiler : on appuie sur R devant
# sa ruche (« View Hive »), on clique une abeille, onglet « Use Item », on clique l'objet, puis la même
# fenêtre « How many … will you feed … ? » qu'avant. Si une étape ne marche pas, on revient à l'ancienne
# méthode (glisser depuis l'inventaire).
USE_ITEM = {"Treat": "Treat", "Blueberry": "Blueberry", "Strawberry": "Strawberry",
            "Pineapple": "Pineapple", "SunflowerSeed": "SunflowerSeed", "Bitterberry": "Bitterberry",
            "Neonberry": "Neonberry", "MoonCharm": "MoonCharm", "AtomicTreat": "AtomicTreat",
            "StarTreat": "StarTreat", "RoyalJelly": "RoyalJelly", "StarJelly": "StarJelly"}
# cases de la ruche à essayer (en bas d'abord : une ruche se remplit par le bas), (dx depuis le milieu, y en 1080p)
HIVE_CELLS = [(-5, 937), (-100, 892), (90, 892), (-5, 847), (-195, 937), (185, 937), (-100, 982), (90, 982)]
USE_ITEM_TAB = (208, 376)        # onglet « Use Item », depuis la croix de la fiche
GRID = (-25, 185, 320, 175)      # grille des objets (x, y, largeur, hauteur), depuis la croix


def in_hive_view(e, f=None):
    """Bouton rouge « R Exit Hive View » en haut, à droite du milieu."""
    import numpy as np
    if f is None:
        f = e.frame()
    if f is None:
        return False
    H, W = f.shape[:2]
    oy = e.quests.oy(f)
    a = e.vision.sub(f, W // 2 + 220, oy + 45, 180, 50)[:, :, :3].astype(np.int16)
    if a.size == 0:
        return False
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    red = (r >= 130) & (g <= 75) & (b <= 95) & (r - b >= 50)
    if red.mean() >= 0.25:
        return True
    from . import report
    if not report.ocr_available():
        return False
    from PIL import Image
    txt = report.ocr_text(Image.fromarray(e.vision.sub(f, W // 2 + 150, oy + 40, 300, 65)[:, :, :3]
                                          .clip(0, 255).astype("uint8")), 7).lower()
    return "exit hive" in txt


def _wait_for(e, test, limit, step=0.2):
    t = 0.0
    while t < limit:
        f = e.frame()
        r = test(f) if f is not None else None
        if r:
            return r
        e.wait(step)
        t += step
    return None


def _feed_at(e, f):
    """Bouton « Feed » de la fenêtre de quantité sur cette image, ou None. L'image de Natro d'abord ;
    en 1080p sous gamescope quelques pixels du texte diffèrent : on essaie aussi les lettres blanches
    prises dans le jeu (même coin haut-gauche que l'image de Natro)."""
    if f is None:
        return None
    H, W = f.shape[:2]
    oy = e.quests.oy(f)
    fx, fy = (54 * W) // 100 - 300, oy + (46 * H) // 100 - 59
    win = e.vision.sub(f, fx, fy, 250, 100)
    p = find(win, _t("general/feed"), 2)
    if p is None:
        p = find(win, template("useitem/feed"), 30)
    return (fx + p[0], fy + p[1]) if p is not None else None


def _feed_window(e, limit=2.0):
    """Position du bouton « Feed » de la fenêtre de quantité (on attend jusqu'à `limit` s), ou None."""
    return _wait_for(e, lambda f: _feed_at(e, f), limit, 0.1)


def _confirm_feed(e, feed_pos, amount, food):
    """Tape la quantité dans la fenêtre « Feed » et valide. True si c'est donné."""
    x, y = feed_pos
    ok_amount, typed = enter_amount(e, x, y, amount)
    if not ok_amount:
        e.log(f"[!] The amount box shows {typed} instead of {amount}: cancelling (nothing fed).")
        e.click_at(x, y + 64)                        # Cancel (comme Natro)
        return False
    e.wait(0.6)
    e.click_at(x, y)                                 # Feed
    e.log(f"Fed {amount} {food}.")
    return True


def _leave_hive_view(e):
    from . import vision
    for _ in range(3):
        f = e.frame()
        x = vision.bee_card_close(f, e.quests.oy(f)) if f is not None else None
        if x is None:
            break
        e.click_at(*x)                               # fermer la fiche de l'abeille
        e.wait(0.4)
    for _ in range(3):
        if not in_hive_view(e):
            break
        e.kb.tap(code_of("KEY_R"))
        e.wait(0.8)
    close_menu(e, "itemmenu")                        # l'inventaire s'ouvre avec View Hive


def _use_item_open(e, f, cx, cy):
    """L'onglet « Use Item » est-il l'onglet actif (jaune vif) ? cx, cy = croix de la fiche."""
    import numpy as np
    x, y = cx + USE_ITEM_TAB[0], cy + USE_ITEM_TAB[1]
    a = e.vision.sub(f, x - 50, y - 10, 100, 22)[:, :, :3].astype(np.int16)
    if a.size == 0:
        return False
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    return float(((r >= 220) & (g >= 190) & (b <= 160)).mean()) >= 0.4


def feed_hive_view(e, item, food, amount):
    """Donne `amount` `item` à une abeille par View Hive → Use Item. True si c'est donné, None si cette
    façon de faire n'a pas marché (on essaiera l'inventaire)."""
    from . import vision
    icon = USE_ITEM.get(item)
    if icon is None or not e.vision.available():
        return None
    e.kb.tap(code_of("KEY_R"))
    if not _wait_for(e, lambda f: in_hive_view(e, f), 3):
        e.dlog("View Hive: no « Exit Hive View » button after R.")
        return None
    e.wait(0.5)                                      # la caméra finit de se placer
    card = None
    for dx, y in HIVE_CELLS:
        f, W, H, oy = _geo(e)
        if f is None:
            break
        e.click_at(W // 2 + dx, round(y * H / 1080))
        card = _wait_for(e, lambda f: vision.bee_card_close(f, oy), 1.2)
        if card:
            break
    if not card:
        e.dlog("View Hive: no bee window opened.")
        e.debug_shot("feed_hive_view")
        _leave_hive_view(e)
        return None
    # la fiche s'ouvre avec une petite animation : on attend que sa croix ne bouge plus
    for _ in range(6):
        e.wait(0.25)
        f = e.frame()
        again = vision.bee_card_close(f, e.quests.oy(f)) if f is not None else None
        if again == card:
            break
        card = again or card
    cx, cy = card
    tab = (cx + USE_ITEM_TAB[0], cy + USE_ITEM_TAB[1])
    if not _wait_for(e, lambda f: _use_item_open(e, f, cx, cy), 0.2):
        for _ in range(3):                           # onglet « Use Item », jusqu'à ce qu'il soit actif
            e.click_at(*tab)
            if _wait_for(e, lambda f: _use_item_open(e, f, cx, cy), 1.0):
                break
        else:
            e.dlog("View Hive: the « Use Item » tab didn't open.")
            e.debug_shot("feed_use_item")
            _leave_hive_view(e)
            return None
    gx, gy, gw, gh = cx + GRID[0], cy + GRID[1], GRID[2], GRID[3]
    tpl = template("useitem/" + icon)

    def spot(f):
        p = find(e.vision.sub(f, gx, gy, gw, gh), tpl, 30)
        return (gx + p[0] + tpl.w // 2, gy + p[1] + tpl.h // 2) if p is not None else None
    pos = _wait_for(e, spot, 1.0)                    # tout tient dans la grille : pas de défilement
    if pos is None:
        e.dlog(f"View Hive: {food} not found in Use Item.")
        e.debug_shot("feed_use_item")
        _leave_hive_view(e)
        return None
    e.click_at(*pos)
    feed_pos = _feed_window(e)
    if feed_pos is None:
        e.dlog("View Hive: the Feed window didn't open.")
        e.debug_shot("feed_use_item")
        _leave_hive_view(e)
        return None
    ok = _confirm_feed(e, feed_pos, amount, food)
    e.wait(0.5)
    _leave_hive_view(e)
    return ok


def feed(e, food, amount=None):
    """nm_Feed(food) : donne `amount` (ce qu'il manque à la quête). True si c'est validé."""
    amount = int(amount or FEED_AMOUNT)
    item = ITEMS.get(food, food.replace(" ", ""))
    e.reset_character()
    e.set_phase(f"Feeding {food}")
    e.log(f"Feeding {amount} {food} to a bee (quest).")
    if e.cfg.get("feed_hive_view", True):
        done = feed_hive_view(e, item, food, amount)
        if done is not None:
            return done
        e.log("View Hive didn't work: feeding from the inventory instead.")
    start = inventory_search(e, item)
    if start is None:
        e.log(f"[!] {food}: not found in the inventory.")
        e.debug_shot("feed_inventory")
        close_menu(e, "itemmenu")
        return False
    feed_pos = None
    for i in range(10):
        f, W, H, oy = _geo(e)
        if f is None:
            break
        feed_pos = _feed_at(e, f)
        if feed_pos is not None:
            break
        sy = locate_item(e, f, item, oy + 150)
        if sy is None:
            break
        drag(e, 30, sy, W // 2, (41 * H) // 100 - 10 * i)     # sur une abeille au milieu
        e.wait(0.5)
    if feed_pos is None:
        feed_pos = _feed_window(e)
    ok = False
    if feed_pos is not None:
        ok = _confirm_feed(e, feed_pos, amount, food)
    else:
        e.log(f"[!] Feeding {food}: the Feed window didn't open.")
        e.debug_shot("feed")
    f, W, H, oy = _geo(e)
    e.mouse_move(350, oy + 100)
    close_menu(e, "itemmenu")
    return ok
