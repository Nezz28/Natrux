"""Memory Match de Natro (nm_MemoryMatch / nm_SolveMemoryMatch, code d'OfficerAC) : on va à la
machine, puis on retourne les cases en retenant chaque objet vu, et on joue les paires connues
en priorité. Mêmes recharges, mêmes positions de cases et mêmes images que Natro."""
import random
import time

import numpy as np

from .machines import geo, img, seek
from .vision import find

GAMES = {  # nom : (recharge, trajet, grille large)
    "Normal": (7200, "normalmm", False),
    "Mega": (14400, "megamm", False),
    "Extreme": (28800, "extrememm", True),
    "Night": (28800, "nightmm", False),
    "Winter": (14400, "wintermm", True),
}


def due(e, game):
    st = e.cfg["collects"].setdefault(game.lower() + "mm", {"enabled": False, "last": 0})
    return st.get("enabled") and time.time() - st.get("last", 0) > GAMES[game][0]


def play(e, game):
    """Aller à la machine et jouer. False si la machine n'a pas été trouvée."""
    st = e.cfg["collects"].setdefault(game.lower() + "mm", {"enabled": False, "last": 0})
    for attempt in range(2):
        e.reset_character(convert=game != "Night")
        e.set_phase(f"{game} Memory Match" + (" (attempt 2)" if attempt else ""))
        e.run_script("gtc", GAMES[game][1])
        if e.press_e_if_prompt():
            e.log(f"{game} Memory Match found.")
            st["last"] = time.time()
            e.save_cfg()
            e.wait(1.5)
            solve(e, game)
            return True
        # pas de bouton E : on garde ce que voit la macro au bout du trajet (settings/debug_mm_*.png)
        e.log(f"{game} Memory Match: no machine prompt at the end of the path (attempt {attempt + 1}).")
        e._last_debug = 0
        e.debug_shot(f"mm_{game.lower()}_try{attempt + 1}")
    if game != "Night":
        st["last"] = time.time()
        e.save_cfg()
    return False


def _same(a, b):
    """Deux cases montrent-elles le même objet ? (Gdip_ImageSearch, variation 10)"""
    if a is None or b is None or a.shape != b.shape:
        return False
    return float((np.abs(a - b) <= 10).all(axis=2).mean()) >= 0.9


def solve(e, game=""):
    f, W, H, oy = geo(e)
    if f is None:
        return
    mx, my = W // 2, H // 2
    wide = GAMES.get(game, (0, "", None))[2]
    if wide is None:
        if seek(e, "memorymatch/MMTitleWide", mx - 250, my - 210, 500, 50, 8, f):
            wide = True
        elif seek(e, "memorymatch/MMTitle", mx - 250, my - 210, 500, 50, 8, f):
            wide = False
        else:
            return
    xoff, tiles = (40, 20) if wide else (0, 16)
    grid = [(mx - 200 + 80 * cx, my - 200 + 80 * cy) for cx in range(1, 6) for cy in range(1, 5)]
    store = [None] * 20               # image de chaque case vue ; 0 = paire déjà faite
    tile, last_tile = 0, 0
    chances, last_chance = 8, False
    for _ in range(10):
        if chances == 2:
            for _ in range(200):
                if seek(e, "memorymatch/Chances1", mx - 275 - xoff, my - 146, 100, 100, 10):
                    last_chance = True
                    break
                e.wait(0.01)
        pair = match = False
        t1 = t2 = 0
        click1 = None
        for click in (1, 2):
            if click == 1:
                for i in range(tiles):            # une paire déjà connue ?
                    for j in range(tiles):
                        if i != j and isinstance(store[i], np.ndarray) and isinstance(store[j], np.ndarray) \
                                and _same(store[i], store[j]):
                            t1, t2, pair = i, j, True
                            store[i] = store[j] = 0
                            break
                    if pair:
                        break
                if pair:
                    last_tile, tile = tile, t1
            else:
                if not pair or last_chance:
                    j = tile                       # la case retournée a-t-elle un double déjà vu ?
                    for i in range(tiles):
                        if i != j and isinstance(store[i], np.ndarray) and isinstance(store[j], np.ndarray) \
                                and _same(store[j], store[i]):
                            t2, match = i, True
                            store[i] = store[j] = 0
                            break
                    if match:
                        last_tile, tile = tile, t2
                if pair:
                    tile = t2
            if not match and not pair:
                for _ in range(20):
                    tile = random.randrange(tiles)
                    if store[tile] is None:
                        break
            x, y = grid[tile][0] - xoff, grid[tile][1]
            e.mouse_move(x, y)
            e.wait(0.4)
            e.kb.click()
            e.wait(0.1)
            e.mouse_move(mx, my - 190)
            e.wait(0.4)
            seen = False
            for _ in range(150):                   # la case est retournée ?
                ff = e.frame()
                if ff is None:
                    break
                box = e.vision.sub(ff, x - 35, y - 20, 45, 30)
                if find(box[:20, :8], img("memorymatch/MMBorder"), 1) is not None \
                        and find(box[10:, 25:], img("memorymatch/MMEmptyTile"), 1) is None:
                    seen = True
                    break
                e.wait(0.01)
            e.wait(0.3)
            if seen and not pair and (click == 1 or not match):
                ff = e.frame()
                store[tile] = e.vision.sub(ff, x - 25, y - 25, 50, 50).copy()
            if click == 1:
                if seek(e, "memorymatch/Chances2", mx - 275 - xoff, my - 146, 100, 100, 10):
                    chances = 2
                click1 = tile
                if pair:
                    tile = t2
            else:
                if not pair and not match and isinstance(store[click1], np.ndarray) \
                        and _same(store[click1], store[tile]):
                    store[click1] = store[tile] = 0      # paire trouvée par chance
                    continue
                if pair or match:
                    tile = last_tile
            if click == 2 and last_chance:
                break
        if last_chance:
            break
    e.mouse_move(350, oy + 100)
    e.wait(1.2)
    e.log(f"{game + ' ' if game else ''}Memory Match done.")
    for _ in range(50):                            # la fenêtre se ferme
        ff, W, H, _ = geo(e)
        if not seek(e, "memorymatch/MMTitle", W // 2 - 250, H // 2 - 210, 500, 50, 8, ff):
            break
        e.wait(0.25)
