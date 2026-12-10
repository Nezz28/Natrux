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
    from . import report
    if not report.ocr_available():
        return None
    from PIL import Image
    want = DISPLAY.get(item, item).lower()
    x0 = 90
    words = report.ocr_words(Image.fromarray(e.vision.sub(f, x0, top, 230, H - top).clip(0, 255)
                                             .astype("uint8")), 11)
    titles = [w for w in words if w[4] >= 15]           # titres : gros texte (pas la description)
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


def inventory_search(e, item, max_scrolls=70):
    """nm_InventorySearch : ouvre l'inventaire, remonte tout en haut puis descend un cran à la fois
    jusqu'à voir l'objet. Renvoie (x, y) où attraper l'objet, ou None."""
    if not open_menu(e, "itemmenu"):
        e.log("[!] Couldn't open the inventory.")
        return None
    for i in range(max_scrolls):
        f, W, H, oy = _geo(e)
        if f is None:
            return None
        top = oy + 150
        area = e.vision.sub(f, 0, top, 306, H - top)
        if find(area, _t("inventory/item"), 6) is None:      # inventaire pas (encore) affiché
            e.wait(0.1)
            continue
        y = locate_item(e, f, item, top)
        if y is not None:
            return 30, y
        if i == 0:
            e.scroll_at(30, oy + 200, 100)                   # tout en haut
        else:
            e.scroll_at(30, oy + 200, -1)                    # un cran vers le bas
        e.wait(0.5)
    return None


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


def feed(e, food, amount=None):
    """nm_Feed(food) : donne `amount` (ce qu'il manque à la quête). True si c'est validé."""
    amount = int(amount or FEED_AMOUNT)
    item = ITEMS.get(food, food.replace(" ", ""))
    e.reset_character()
    e.set_phase(f"Feeding {food}")
    e.log(f"Feeding {amount} {food} to a bee (quest).")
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
        fx = (54 * W) // 100 - 300
        win = e.vision.sub(f, fx, oy + (46 * H) // 100 - 59, 250, 100)
        p = find(win, _t("general/feed"), 2)
        if p is not None:
            feed_pos = (fx + p[0], oy + (46 * H) // 100 - 59 + p[1])
            break
        sy = locate_item(e, f, item, oy + 150)
        if sy is None:
            break
        drag(e, 30, sy, W // 2, (41 * H) // 100 - 10 * i)     # sur une abeille au milieu
        e.wait(0.5)
    if feed_pos is None:
        for _ in range(20):
            e.wait(0.1)
            f, W, H, oy = _geo(e)
            fx, fy = (54 * W) // 100 - 300, oy + (46 * H) // 100 - 59
            p = find(e.vision.sub(f, fx, fy, 250, 100), _t("general/feed"), 2)
            if p is not None:
                feed_pos = (fx + p[0], fy + p[1])
                break
    ok = False
    if feed_pos is not None:
        x, y = feed_pos
        ok_amount, typed = enter_amount(e, x, y, amount)   # case du nombre
        if not ok_amount:
            e.log(f"[!] The amount box shows {typed} instead of {amount}: cancelling (nothing fed).")
            e.click_at(x, y + 64)                    # Cancel (comme Natro)
            f, W, H, oy = _geo(e)
            e.mouse_move(350, oy + 100)
            close_menu(e, "itemmenu")
            return False
        e.wait(0.6)
        e.click_at(x, y)                        # Feed
        e.log(f"Fed {amount} {food}.")
        ok = True
    else:
        e.log(f"[!] Feeding {food}: the Feed window didn't open.")
        e.debug_shot("feed")
    f, W, H, oy = _geo(e)
    e.mouse_move(350, oy + 100)
    close_menu(e, "itemmenu")
    return ok
