"""Machines de Natro, recopiées de natro_macro.ahk : Ant Pass (+ Ant Challenge), Robo Pass,
Blender, Wind Shrine, Sticker Stack, Sticker Printer, Auto Field Boost, choix des amulettes.
Mêmes temps, mêmes clics (en pixels depuis le centre du jeu, comme Natro) et mêmes images
(natro/images/natro/…, sorties de nm_image_assets par tools/extract_natro_images.py)."""
import time

import numpy as np

from .vision import find, template

BLENDER_ITEMS = ["RedExtract", "BlueExtract", "Enzymes", "Oil", "Glue", "TropicalDrink", "Gumdrops",
                 "MoonCharms", "Glitter", "StarJelly", "PurplePotion", "SoftWax", "HardWax", "SwirledWax",
                 "CausticWax", "FieldDice", "SmoothDice", "LoadedDice", "SuperSmoothie", "Turpentine"]
SHRINE_ITEMS = ["RedExtract", "BlueExtract", "Enzymes", "Oil", "Glue", "TropicalDrink", "Gumdrops",
                "MoonCharms", "Glitter", "Starjelly", "PurplePotion", "SoftWax", "HardWax", "SwirledWax",
                "CausticWax", "FieldDice", "SmoothDice", "LoadedDice", "Turpentine", "Blueberry",
                "Strawberry", "Pineapple", "Sunflower", "AntPass", "CloudVial"]
PRINTER_EGGS = ["Basic", "Silver", "Gold", "Diamond", "Mythic"]
FIELD_BOOSTER = {"pine tree": ("blue", 1), "bamboo": ("blue", 1), "blue flower": ("blue", 3),
                 "stump": ("blue", 1), "rose": ("red", 1), "strawberry": ("red", 1), "mushroom": ("red", 3),
                 "pepper": ("red", 1), "sunflower": ("mountain", 3), "dandelion": ("mountain", 3),
                 "spider": ("mountain", 2), "clover": ("mountain", 2), "pineapple": ("mountain", 2),
                 "pumpkin": ("mountain", 1), "cactus": ("mountain", 1), "mountain top": ("none", 0),
                 "coconut": ("none", 0)}


def pretty(item):
    """« RedExtract » → « Red Extract »."""
    out = ""
    for i, c in enumerate(item):
        if c.isupper() and i and not item[i - 1].isupper():
            out += " "
        out += c
    return out


def img(name):
    return template("natro/" + name)


# ------------------------------------------------------------------ outils écran
def geo(e):
    """(f, W, H, offsetY) comme windowWidth / windowHeight / offsetY de Natro."""
    f = e.frame()
    if f is None:
        return None, 0, 0, 0
    H, W = f.shape[:2]
    return f, W, H, e.vision.oy(f)


def seek(e, name, x, y, w, h, var=2, f=None):
    """Gdip_ImageSearch dans la zone (x, y, w, h) : position dans l'image du jeu, ou None."""
    if f is None:
        f = e.frame()
    if f is None:
        return None
    pos = find(e.vision.sub(f, x, y, w, h), img(name), var)
    return None if pos is None else (max(int(x), 0) + pos[0], max(int(y), 0) + pos[1])


def find_all(hay, tpl, var, limit=8):
    """Toutes les positions d'un modèle (Instances de Gdip_ImageSearch), triées de gauche à droite."""
    out = []
    hay = hay.copy()
    for _ in range(limit):
        pos = find(hay, tpl, var)
        if pos is None:
            break
        out.append(pos)
        x, y = pos
        hay[y:y + tpl.h, x:x + tpl.w] = -999          # on efface et on cherche la suivante
    return sorted(out)


def press_e(e):
    e.tap("interact", 0.1)


def click(e, x, y, pause=0.15):
    if e.on_help_button(x, y):
        return
    e.mouse_move(x, y)
    e.wait(pause)
    e.kb.click()


def close_question(e):
    """Question « Yes / No » oubliée au milieu de l'écran (ex. « Harvest the Planter before it's done
    growing? ») : elle assombrit l'image et plus rien n'est reconnu. On répond « No »."""
    if not e.vision.available():
        return False
    for n in range(3):
        f, W, H, oy = geo(e)
        if f is None or not seek(e, "general/yes", W // 2 - 250, H // 2 - 52, 500, 150, 2, f):
            return n > 0
        no = seek(e, "general/no", W // 2 - 250, H // 2 - 52, 500, 150, 10, f)
        if no is None:
            return n > 0
        if n == 0:
            e.log("A Yes / No question was left open: answering No.")
        click(e, no[0], no[1])
        e.mouse_move(350, oy + 100)
        e.wait(0.4)
    return True


LOSS = r"discard|permanent|delete|trash|robux|purchase"


def is_loss(e, f, yes, words=LOSS):
    """La question au milieu de l'écran fait-elle perdre quelque chose (« Permanently discard …
    Sticker? ») ? `yes` : position du bouton. Natrux n'y répond jamais « Yes »."""
    import re
    from . import report
    if f is None or not report.ocr_available():
        return False
    from PIL import Image
    W = f.shape[1]
    # le texte blanc juste au-dessus du bouton : tel quel, puis seul (en noir sur blanc)
    crop = e.vision.sub(f, W // 2 - 205, max(yes[1] - 145, 0), 410, 115)[:, :, :3].clip(0, 255).astype("uint8")
    alone = ((crop.min(2) < 185) * 255).astype("uint8")
    txt = report.ocr_text(Image.fromarray(crop))
    if not re.search(words, txt, re.I):
        txt = report.ocr_text(Image.fromarray(alone))
    if not re.search(words, txt, re.I):
        return False
    e.log(f"[!] The game asks “{' '.join(txt.split())[:80]}”: answering No.")
    return True


def yes_prompts(e, limit=16):
    """Clique « Yes » tant que la question revient ; renvoie le nombre de clics."""
    n = 0
    for i in range(limit):
        e.wait(0.25)
        f, W, H, _ = geo(e)
        pos = seek(e, "general/yes", W // 2 - 250, H // 2 - 52, 500, 150, 2, f)
        if pos and is_loss(e, f, pos):
            close_question(e)
            break
        if pos:
            click(e, pos[0] - 50, pos[1])
            e.wait(0.1)
            n += 1
        elif n:
            break
    return n


# ------------------------------------------------------------------ amulettes
_amulet_ocr_t = [0.0]


def _find_keep(e, f, W, H, ocr=True, force=False):
    """Bouton « Keep Old » : par ses couleurs (voir amulets.find_window), sinon l'image de Natro,
    sinon le texte lu par tesseract. Renvoie ((x, y), (dx, dy)) : on clique en (x + dx, y + dy)."""
    from . import amulets
    win = amulets.find_window(f)
    if win is not None:
        return amulets.center(win["keep"]), (0, 0)
    pos = find(e.vision.sub(f, W // 2 - 250, 0, 500, H), img("general/keep"), 2)
    if pos is not None:
        return (max(W // 2 - 250, 0) + pos[0], pos[1]), (10, 10)
    from . import report
    if not ocr or not report.ocr_available() or (not force and time.time() - _amulet_ocr_t[0] < 4):
        return None
    _amulet_ocr_t[0] = time.time()
    from PIL import Image
    x0 = max(W // 2 - 400, 0)
    area = e.vision.sub(f, x0, 0, 800, H)
    words = report.ocr_words(Image.fromarray(area.clip(0, 255).astype("uint8")), 11)
    for i, (txt, x, y, w, h) in enumerate(words):
        nxt = words[i + 1][0].lower() if i + 1 < len(words) else ""
        if txt.lower().startswith("keep") and nxt.startswith("old"):
            return (x0 + x, y), (w // 2, h // 2)
    return None


def _leave_to_player(e, kind, why):
    """Réglage « I choose » (ou « Best one » pas sûr) : on laisse la fenêtre et on prévient."""
    if getattr(e, "_amulet_waiting", False):
        return
    e._amulet_waiting = True
    what = f"{kind} amulet" if kind else "amulet"
    e.log(f"New {what}: left on screen for you to choose ({why}).")
    try:
        e.alert(f"New {what} waiting for you in Bee Swarm: Keep Old or Replace? ({why})")
        e.wh_status(f"New {what}: your choice ({why})", screen=True)
    except Exception:  # noqa: BLE001
        pass


def _replace(e, win, kind):
    from . import amulets, report
    e.log(f"Taking the new {kind} amulet (Replace).".replace("  ", " "))
    x, y = amulets.center(win["replace"])
    for _ in range(4):
        e.mouse_move(x - 3, y)
        e.wait(0.1)
        click(e, x, y, 0.25)
        for _ in range(15):                     # confirmation éventuelle (« Yes »)
            e.wait(0.2)
            f, W, H, oy = geo(e)
            if f is None:
                return
            yes = seek(e, "general/yes", W // 2 - 250, 0, 500, H, 2, f)
            if yes is None and report.ocr_available():
                from PIL import Image
                x0 = max(W // 2 - 400, 0)
                for txt, wx, wy, ww, wh in report.ocr_words(
                        Image.fromarray(e.vision.sub(f, x0, 0, 800, H).clip(0, 255).astype("uint8")), 11):
                    if txt.lower().strip(".!") == "yes":
                        yes = (x0 + wx + ww // 2, wy + wh // 2)
                        break
            if yes is not None and is_loss(e, f, yes, "sticker|robux"):
                close_question(e)
            elif yes is not None:
                click(e, yes[0], yes[1])
                e.wait(0.5)
            if amulets.find_window(geo(e)[0]) is None:
                return
        e.mouse_move(350, geo(e)[3] + 100)
    e.log(f"[!] The {kind} amulet window is still open: choose yourself.".replace("  ", " "))


def amulet_prompt(e, decision=None, kind=""):
    """nm_AmuletPrompt : que faire de la nouvelle amulette (réglage de cette amulette si
    `decision` n'est pas donné : Keep old, Best one ou I choose). True si la fenêtre était là."""
    from . import amulets
    f, W, H, oy = geo(e)
    if f is None:
        return False
    win = amulets.find_window(f)
    hit = None
    if win is None:
        hit = _find_keep(e, f, W, H)
        if hit is None and getattr(e, "_amulet_waiting", False):
            # laissée au joueur : une seule image ratée (effet, jeton devant) ne veut pas dire qu'il
            # a choisi, sinon on cliquerait Keep Old à sa place juste après
            for _ in range(4):
                e.wait(0.3)
                f, W, H, oy = geo(e)
                if f is None:
                    return True
                win = amulets.find_window(f)
                hit = None if win is not None else _find_keep(e, f, W, H, force=True)
                if win is not None or hit is not None:
                    return True
        if hit is None:
            e._amulet_waiting = False             # plus de fenêtre : le joueur a choisi
            return False
    if getattr(e, "_amulet_waiting", False):
        return True                               # déjà laissée au joueur : on n'y touche pas
    if not decision and not kind and win is not None:
        kind = amulets.kind_of(f, win)            # trouvée en cours de route : on lit son titre
    decision = decision or amulets.mode(e.cfg, kind)
    if hasattr(e, "debug_shot"):
        e.debug_shot("amulet")                    # ce que Natrux a vu
    if decision == "best":
        old, new = amulets.read(f, win) if win is not None else (None, None)
        if old is None:
            _leave_to_player(e, kind, "couldn't read the two amulets")
            return True
        verdict = amulets.compare(old, new)
        e.log(f"Old amulet: {amulets.describe(old)}")
        e.log(f"New amulet: {amulets.describe(new)}")
        if verdict == "mixed":
            _leave_to_player(e, kind, "better on some stats, worse on others")
            return True
        decision = verdict
    if decision == "me":
        _leave_to_player(e, kind, "your setting")
        return True
    if decision == "replace" and win is not None:
        _replace(e, win, kind)
        return True
    (px, py), (dx, dy) = hit if hit is not None else (amulets.center(win["keep"]), (0, 0))
    e.log(f"Keeping the old {kind} amulet.".replace("  ", " "))
    for _ in range(8):
        # Roblox ne prend le clic que si la souris a bougé au-dessus du bouton juste avant
        e.mouse_move(px + dx - 3, py + dy)
        e.wait(0.1)
        click(e, px + dx, py + dy, 0.25)
        e.mouse_move(350, oy + 100)
        e.wait(0.6)
        f, W, H, _ = geo(e)
        if f is None:
            return True
        hit = _find_keep(e, f, W, H, force=True)
        if hit is None:
            return True
        (px, py), (dx, dy) = hit
    e.log(f"[!] The {kind} amulet window is still open: click Keep Old yourself.".replace("  ", " "))
    if hasattr(e, "debug_shot"):
        e.debug_shot("amulet_stuck")
    return True


# ------------------------------------------------------------------ Ant Pass / Robo Pass
def _pass_state(e):
    f, W, H, oy = geo(e)
    for state in ("passfull", "passcooldown", "passnone"):
        if seek(e, "collect/" + state, W // 2 - 200, oy, 400, 125, 2, f):
            return state
    return None


def ant(e):
    """nm_Ant : prendre l'Ant Pass (toutes les 2 h), puis faire l'Ant Challenge si demandé."""
    c = e.cfg.setdefault("ant", {"action": "Pass", "buy": False, "amulet": "keep"})
    st = e.cfg["collects"].setdefault("antpass", {"enabled": False, "last": 0})
    num = getattr(e, "_ant_passes", 2)
    challenge = c.get("action") == "Challenge"
    quest = getattr(e, "quest_ant", False)
    if not ((st.get("enabled") and (num < 10 or challenge) and time.time() - st.get("last", 0) > 7200)
            or (quest and (num > 0 or c.get("buy")))):
        return
    for attempt in range(2):
        e.reset_character(convert=True)
        e.set_phase("Ant Challenge" if (quest or challenge) else "Collecting: Ant Pass")
        e.run_script("gtc", "antpass")
        if e.press_e_if_prompt():
            st["last"] = time.time()
            num += 1
            e.log("Collected: Ant Pass.")
            e.stats.collects += 1
            break
        state = _pass_state(e)
        if state == "passfull":
            num = 10
            e.log("Ant Passes: 10/10 already.")
            break
        if state == "passcooldown":
            st["last"] = time.time()
            break
    e._ant_passes = num
    e.save_cfg()
    if not (quest or challenge):
        return
    e.quest_ant = False
    e.nm_walk(12, "forward", "right")
    e.nm_walk(4, "forward")
    e.wait(0.5)
    for attempt in range(2):
        if e.press_e_if_prompt():
            e._ant_passes = max(e._ant_passes - 1, 0)
            e.set_phase("Ant Challenge")
            e.wait(0.5)
            e.tap("sprinkler")
            e.nm_walk(9, "back")
            e.nm_walk(3, "right", "forward")
            e.nm_walk(1, "forward")
            from .inputs import BTN_LEFT
            e.kb.down(BTN_LEFT)
            got = False
            try:
                for _ in range(420):                # le défi dure ~5 min (+ marge)
                    if amulet_prompt(e, None, "Ant"):
                        got = True
                        break
                    e.wait(1)
            finally:
                e.kb.up(BTN_LEFT)
            if not got:
                e.log("[!] Ant Challenge: the amulet window wasn't seen (Keep Old).")
                e.debug_shot("ant_amulet")
            e.log("Ant Challenge done.")
            return
        if _pass_state(e) == "passnone":
            e._ant_passes = 0
            if c.get("buy") and attempt == 0:
                e.nm_walk(6, "left")
                e.nm_walk(10, "back", "left")
                e.wait(0.2)
                if not e.press_e_if_prompt():
                    e.log("Can't buy an Ant Pass.")
                    return
                e.log("Bought an Ant Pass.")
                e.nm_walk(10, "forward", "right")
                e.nm_walk(6, "right")
                e.wait(0.2)
                continue
            e.log("No Ant Pass in your inventory: no Ant Challenge.")
            return


def robo(e):
    """nm_RoboPass : toutes les 22 h, tant qu'il y en a moins de 10."""
    st = e.cfg["collects"].setdefault("robopass", {"enabled": False, "last": 0})
    num = getattr(e, "_robo_passes", 1)
    if not (st.get("enabled") and num < 10 and time.time() - st.get("last", 0) > 79200):
        return
    for attempt in range(2):
        e.reset_character(convert=True)
        e.set_phase("Collecting: Robo Pass" + (" (attempt 2)" if attempt else ""))
        e.run_script("gtc", "robopass")
        if e.press_e_if_prompt():
            st["last"] = time.time()
            num += 1
            e.log("Collected: Robo Pass.")
            e.stats.collects += 1
            break
        state = _pass_state(e)
        if state == "passfull":
            num = 10
            break
        if state == "passcooldown":
            st["last"] = time.time()
            break
    e._robo_passes = num
    e.save_cfg()


# ------------------------------------------------------------------ Sticker Printer
def sticker_printer(e):
    c = e.cfg.setdefault("sticker_printer", {"enabled": False, "egg": "Basic", "last": 0})
    if not c.get("enabled") or time.time() - c.get("last", 0) <= 3600:
        return
    for attempt in range(2):
        e.reset_character(convert=True)
        e.set_phase("Sticker Printer" + (" (attempt 2)" if attempt else ""))
        e.run_script("gtc", "stickerPrinter")
        if not e.press_e_if_prompt():
            continue
        e.wait(0.5)
        f, W, H, _ = geo(e)
        box = (W // 2 + 150, 4 * H // 10 + 160, 100, 60)
        if seek(e, "stickerprinter/stickerprinterCD", *box, 10, f):
            e.log("Sticker Printer is on cooldown.")
            e.wait(0.5)
            press_e(e)
            break
        offs = {"basic": -95, "silver": -40, "gold": 15, "diamond": 70, "mythic": 125}
        click(e, W // 2 + offs.get(c.get("egg", "Basic").lower(), -95), 4 * H // 10 - 20, 0.2)
        e.wait(0.2)
        if not seek(e, "stickerprinter/stickerprinterConfirm", *box, 10):
            e.log("[!] No eggs left for the Sticker Printer: turned off.")
            c["enabled"] = False
            e.wait(0.5)
            press_e(e)
            break
        click(e, W // 2 + 225, 4 * H // 10 + 195, 0.2)
        yes_prompts(e)
        e.wait(8)                               # le temps d'imprimer
        e.log(f"Sticker Printer: printed ({c.get('egg', 'Basic')} egg).")
        break
    if c.get("enabled"):
        c["last"] = time.time()
    e.save_cfg()


# ------------------------------------------------------------------ Blender
def _blender_slots(c):
    slots = c.setdefault("slots", [])
    while len(slots) < 3:
        slots.append({"item": "None", "amount": 1, "repeat": 1, "end": 0})
    return slots


def _blender_rotate(e, c):
    """nm_BlenderRotation : prochain emplacement qui a encore quelque chose à faire."""
    slots = _blender_slots(c)
    for _ in range(3):
        s = slots[c.get("rot", 0)]
        if s["item"] != "None" and (s["repeat"] == "Infinite" or int(s["repeat"]) > 0):
            return True
        c["rot"] = (c.get("rot", 0) + 1) % 3
    if c.get("enabled"):
        c["enabled"] = False
        e.log("Blender: nothing left to craft, turned off.")
    return False


def _blender_times(c, start_rot, now):
    """Heure de fin de chaque fabrication, à la suite (5 min par objet), comme Natro."""
    slots = _blender_slots(c)
    t = now
    r = start_rot
    for _ in range(3):
        s = slots[r]
        if s["item"] != "None" and (s["repeat"] == "Infinite" or int(s["repeat"]) > 0 or r == start_rot):
            t += int(s["amount"]) * 300
            s["end"] = t
        r = (r + 1) % 3


def blender(e):
    c = e.cfg.setdefault("blender", {"enabled": False, "rot": 0, "last_rot": 0, "claim": False})
    slots = _blender_slots(c)
    if not c.get("enabled") or not _blender_rotate(e, c):
        return
    if time.time() < slots[c.get("last_rot", 0)].get("end", 0) or time.time() < c.get("retry", 0):
        return
    for attempt in range(2):
        e.reset_character(convert=True)
        e.set_phase("Blender" + (" (attempt 2)" if attempt else ""))
        e.run_script("gtc", "blender")
        if not e.press_e_if_prompt():
            continue
        e.wait(0.5)
        f, W, H, _ = geo(e)
        cy = int(0.48 * H)
        sx, sy = W // 2 - 275, cy - 220
        if seek(e, "general/CancelCraft", sx, sy, 550, 400, 2, f):
            click(e, W // 2 + 230, cy + 130)
        busy = seek(e, "general/EndCraftR", sx, sy, 550, 400, 3, f)
        if busy and not c.get("claim"):
            e.log("Blender is still crafting.")
            click(e, W // 2 - 250, cy - 200)
            c["retry"] = time.time() + 600
            break
        if busy:
            c["claim"] = False
            click(e, W // 2 - 120, cy + 120)
        if seek(e, "general/EndCraftG", sx, sy, 550, 400, 4, f):
            click(e, W // 2 - 120, cy + 120)
        e.wait(0.8)
        rot = c.get("rot", 0)
        s = slots[rot]
        for i in range(60):
            if seek(e, f"general/{s['item']}B", sx, sy, 170, 245, 2):
                e.wait(0.2)
                if seek(e, "general/NoItems", sx, sy, 553, 400, 2):
                    e.log(f"Blender: no {pretty(s['item'])} left.")
                    slots[rot] = {"item": "None", "amount": 1, "repeat": 1, "end": 0}
                    if not _blender_rotate(e, c):
                        break
                    s = slots[c["rot"]]
                    rot = c["rot"]
                    continue
                click(e, W // 2, cy + 130)                     # menu de l'objet
                e.mouse_move(W // 2 - 60, cy + 140)            # « + » : quantité
                e.wait(0.15)
                for _ in range(max(int(s["amount"]) - 1, 0)):
                    e.kb.click()
                    e.wait(0.03)
                e.wait(0.2)
                _blender_times(c, rot, time.time())
                c["last_rot"] = rot
                c["claim"] = True
                if s["repeat"] != "Infinite":
                    s["repeat"] = int(s["repeat"]) - 1
                c["rot"] = (rot + 1) % 3
                _blender_rotate(e, c)
                click(e, W // 2 + 70, cy + 130)                # Confirm
                e.wait(0.1)
                click(e, W // 2 - 250, cy - 200)               # fermer
                e.log(f"Blender: crafting {s['amount']} {pretty(s['item'])}.")
                e.save_cfg()
                return
            click(e, W // 2 + 230, cy + 110)                   # objet suivant
            e.wait(0.1)
        if attempt == 1:
            e.log("[!] Blender: couldn't find the item.")
            click(e, W // 2 - 250, cy - 200)
            _blender_times(c, rot, time.time())
    e.save_cfg()


# ------------------------------------------------------------------ Wind Shrine
def _shrine_slots(c):
    slots = c.setdefault("slots", [])
    while len(slots) < 2:
        slots.append({"item": "None", "amount": 1, "repeat": 1})
    return slots


def _shrine_rotate(e, c):
    slots = _shrine_slots(c)
    for _ in range(2):
        s = slots[c.get("rot", 0)]
        if s["item"] != "None" and (s["repeat"] == "Infinite" or int(s["repeat"]) > 0):
            return True
        c["rot"] = (c.get("rot", 0) + 1) % 2
    if c.get("enabled"):
        c["enabled"] = False
        e.log("Wind Shrine: nothing left to donate, turned off.")
    return False


def wind_shrine(e):
    c = e.cfg.setdefault("shrine", {"enabled": False, "rot": 0, "last": 0})
    if not c.get("enabled") or not _shrine_rotate(e, c) or time.time() - c.get("last", 0) <= 3600:
        return
    slots = _shrine_slots(c)
    for attempt in range(2):
        e.reset_character(convert=True)
        e.set_phase("Wind Shrine" + (" (attempt 2)" if attempt else ""))
        e.run_script("gtc", "WindShrine")
        if not e.press_e_if_prompt():
            continue
        e.wait(2 + float(e.cfg.get("key_delay_ms", 20)) / 1000)
        f, W, H, _ = geo(e)
        click(e, W // 2, int(0.74 * H) - 5)                    # dialogue
        e.wait(0.3)
        cx, cy = int(0.515 * W), int(0.535 * H)
        s = slots[c.get("rot", 0)]
        for i in range(60):
            e.wait(0.15)
            if seek(e, f"general/Shrine__{s['item']}", cx - 250, cy - 100, 500, 300, 2):
                e.wait(0.2)
                e.mouse_move(cx + 157, cy + 40)                # « + »
                e.wait(0.15)
                for _ in range(max(int(s["amount"]) - 1, 0)):
                    e.kb.click()
                    e.wait(0.035)
                e.wait(0.3)
                click(e, cx - 72, cy + 116)                    # Donate
                e.wait(2)
                for _ in range(500):                            # on passe les dialogues
                    f, W, H, _ = geo(e)
                    pos = seek(e, "general/dialog", W // 2 - 50, 2 * H // 3, 100, H // 3, 10, f)
                    if pos is None:
                        break
                    click(e, W // 2, pos[1] - 15, 0.05)
                    e.wait(0.15)
                e.wait(0.5)
                _shrine_loot(e)
                e.log(f"Wind Shrine: donated {s['amount']} {pretty(s['item'])}.")
                if s["repeat"] != "Infinite":
                    s["repeat"] = int(s["repeat"]) - 1
                c["rot"] = (c.get("rot", 0) + 1) % 2
                _shrine_rotate(e, c)
                c["last"] = time.time()
                e.save_cfg()
                return
            click(e, cx + 157, cy - 45)                        # objet suivant
            e.wait(0.1)
        if attempt == 1:
            e.log("[!] Wind Shrine: couldn't find the item.")
    c["last"] = time.time()
    e.save_cfg()


def _shrine_loot(e):
    e.nm_walk(7, "right", "forward")
    e.nm_walk(10, "forward")
    e.nm_walk(10, "forward", "right")
    e.nm_walk(7, "back")
    e.nm_walk(2, "right")
    e.nm_walk(3.75, "back")
    e.nm_walk(3, "left")
    for _ in range(4):
        e.nm_walk(5, "left")
        e.nm_walk(1.5, "back")
        e.nm_walk(5, "right")
        e.nm_walk(1.5, "back")
    for _ in range(2):
        e.nm_walk(15, "left")
        e.nm_walk(1, "forward")
        e.nm_walk(15, "right")
        e.nm_walk(1, "forward")
    e.nm_walk(15, "left")
    for _ in range(4):
        e.nm_walk(1.5, "forward")
        e.nm_walk(5, "right")
        e.nm_walk(1.5, "forward")
        e.nm_walk(5, "left")


# ------------------------------------------------------------------ Sticker Stack
def _stack_time(e, f, W, H):
    """Durée du Stack Boost affichée (« MM:SS) »), lue avec les chiffres de Natro."""
    box = e.vision.sub(f, W // 2 - 275, 4 * H // 10, 550, 220)
    paren = find(box[:45, 275:], img("stickerstack/stickerstackdigits__)"), 20)
    if paren is None:
        return None
    x0 = 275 + paren[0]
    digits = {}
    for n in range(10):
        for x, _y in find_all(box[:45, x0:], img(f"stickerstack/stickerstackdigits__{n}"), 20, 4):
            digits[x0 + x] = str(n)
    num = "".join(digits[x] for x in sorted(digits))
    if len(num) == 4 and num.endswith("0"):
        return 60 * int(num[:2]) + int(num[2:])
    return None


def sticker_stack(e):
    c = e.cfg.setdefault("sticker_stack", {"enabled": False, "item": "Sticker", "auto_timer": True,
                                           "timer": 900, "hive": False, "cub": False, "voucher": False,
                                           "last": 0})
    if not c.get("enabled") or time.time() - c.get("last", 0) <= int(c.get("timer", 900)):
        return
    for attempt in range(2):
        e.reset_character(convert=True)
        e.set_phase("Sticker Stack" + (" (attempt 2)" if attempt else ""))
        e.run_script("gtc", "stickerstack")
        if not e.press_e_if_prompt():
            continue
        e.wait(0.5)
        f, W, H, _ = geo(e)
        t = _stack_time(e, f, W, H)
        if t:
            e.log(f"Stack Boost time: {t // 60}:{t % 60:02d}.")
            if c.get("auto_timer", True):
                c["timer"] = t
        x0, y0 = W // 2 - 275, 4 * H // 10
        stack, pos = None, None
        if "Sticker" in c.get("item", "Sticker"):
            for name, label, on in (("stickernormal", "Sticker", True), ("stickernormalalt", "Sticker", True),
                                    ("stickerhive", "Hive Skin", c.get("hive")),
                                    ("stickercub", "Cub Skin", c.get("cub")),
                                    ("stickervoucher", "Voucher", c.get("voucher"))):
                if on:
                    pos = seek(e, "stickerstack/" + name, x0, y0, 275, 220, 25, f)
                    if pos:
                        stack = label
                        break
        if pos:
            e.mouse_move(pos[0] + 26, pos[1] - 10)
            if c.get("auto_timer", True):
                c["timer"] = int(c.get("timer", 900)) + 10
        elif "Tickets" in c.get("item", "Sticker"):
            stack = "Tickets"
            e.mouse_move(W // 2 + 105, 4 * H // 10 - 78)
        else:
            e.log("[!] No stickers left to stack: Sticker Stack turned off.")
            c["enabled"] = False
            e.wait(0.5)
            press_e(e)
            break
        e.wait(0.1)
        e.kb.click()
        n = yes_prompts(e)
        if n == 0 and stack == "Tickets":
            e.log("[!] No tickets left: Sticker Stack turned off.")
            c["enabled"] = False
            e.wait(0.5)
            press_e(e)
            break
        e.wait(2)
        e.log(f"Sticker Stack: stacked ({stack}).")
        break
    if c.get("enabled"):
        c["last"] = time.time()
    e.save_cfg()


# ------------------------------------------------------------------ Auto Field Boost
class FieldBoost:
    """nm_AutoFieldBoost + nm_fieldBoostDice / Glitter / Booster, pendant la récolte."""

    def __init__(self, e):
        self.e = e
        self.rolling = False
        self.use_glitter = False
        self.use_booster = False
        self.glitter_check_at = None

    @property
    def c(self):
        return self.e.cfg.setdefault("afb", {
            "enabled": False, "refresh": 15, "booster": True, "dice": False, "dice_slot": 2,
            "dice_limit": 0, "glitter": False, "glitter_slot": 3, "glitter_limit": 0, "hours_limit": 0,
            "last_boosted": 0, "by": "none", "stacks": 0, "dice_used": 0, "glitter_used": 0})

    def boosted(self, field, variant=0):
        """nm_fieldBoostCheck : l'icône de boost du champ est dans la barre des buffs."""
        f, W, H, oy = geo(self.e)
        if f is None:
            return False
        name = f"boost/boost__{field.replace(' ', '').lower()}{variant}"
        try:
            tpl = img(name)
        except (FileNotFoundError, OSError):
            return False
        row = self.e.vision.sub(f, 0, oy + 36, W, 38)
        for i in range(W // 38):
            ico = i * 38
            if find(row[:, ico:ico + 38 + tpl.w], tpl, 35) is None:
                continue
            p = f[min(oy + 73, H - 1), ico, :3]
            if 0xa6 <= p[0] <= 0xcf and 0xb2 <= p[1] <= 0xdb and 0xb8 <= p[2] <= 0xe1:
                continue                                   # les vents, pas un booster
            if 0xb8 <= p[0] <= 0xe1 and 0xa4 <= p[1] <= 0xcd and 0x3a <= p[2] <= 0x63:
                return True
        return False

    def plan(self, field):
        c = self.c
        if not c.get("enabled"):
            return
        start = getattr(self.e, "_session_start", None) or self.e.stats.start
        if c.get("hours_limit") and time.time() - start > float(c["hours_limit"]) * 3600:
            c["enabled"] = False
            self.e.log("Auto Field Boost: time limit reached, turned off.")
            return
        since = time.time() - c.get("last_boosted", 0)
        if self.rolling or self.use_glitter or 0 <= since <= float(c.get("refresh", 15)) * 60:
            return
        if since >= 15 * 60:
            c["stacks"], c["by"] = 0, "none"
        booster = FIELD_BOOSTER.get(field.lower(), ("none", 0))[0]
        if c.get("booster") and booster != "none" and self.e.booster_ready(booster):
            self.use_booster = True
        by = c.get("by", "none")
        if c.get("dice") and (by in ("none", "glitter", "bbooster", "rbooster", "mbooster")
                              or (by == "dice" and not c.get("glitter"))):
            self.rolling = True
            self.e.log("Auto Field Boost: rolling dice.")
        if c.get("glitter") and not self.rolling and by in ("none", "dice", "bbooster", "rbooster", "mbooster"):
            self.use_glitter = True
            self.e.log("Auto Field Boost: glitter.")

    def booster(self, field):
        """Avant d'aller au champ : le booster gratuit qui boost ce champ."""
        if not self.use_booster:
            return
        self.use_booster = False
        booster = FIELD_BOOSTER.get(field.lower(), ("none", 0))[0]
        if booster == "none":
            return
        self.e.use_booster(booster)
        self.e.wait(5)
        if self.boosted(field):
            c = self.c
            c["last_boosted"] = time.time()
            c["by"] = booster[0] + "booster"
            c["stacks"] = int(c.get("stacks", 0)) + FIELD_BOOSTER[field.lower()][1]
            self.e.log("Auto Field Boost: field boosted by the booster.")

    def tick(self, field):
        """Pendant la récolte (environ chaque seconde)."""
        c = self.c
        if not c.get("enabled"):
            return
        self.plan(field)
        if self.rolling:
            if not self.boosted(field):
                self.e.tap(f"slot{int(c.get('dice_slot', 2))}" if int(c.get("dice_slot", 2)) > 1 else "sprinkler")
                c["dice_used"] = int(c.get("dice_used", 0)) + 1
                if c.get("dice_limit") and c["dice_used"] >= int(c["dice_limit"]):
                    self.rolling = False
                    c["dice"] = False
                    self.e.log("Auto Field Boost: dice limit reached.")
            else:
                self.rolling = False
                if c.get("by") != "dice" or not c.get("stacks"):
                    c["stacks"] = int(c.get("stacks", 0)) + 1
                    c["by"] = "dice"
                c["last_boosted"] = time.time()
                self.e.log("Auto Field Boost: field boosted by dice.")
        if self.use_glitter:
            # Ne pas attendre deux secondes avec les touches de marche enfoncées,
            # ni relancer tick() pendant cette attente.
            if self.glitter_check_at is None:
                slot = int(c.get("glitter_slot", 3))
                self.e.tap(f"slot{slot}" if slot > 1 else "sprinkler")
                self.glitter_check_at = self.e.clock + 2
                return
            if self.e.clock < self.glitter_check_at:
                return
            self.glitter_check_at = None
            if self.boosted(field):
                self.use_glitter = False
                c["glitter_used"] = int(c.get("glitter_used", 0)) + 1
                if c.get("glitter_limit") and c["glitter_used"] >= int(c["glitter_limit"]):
                    c["glitter"] = False
                c["last_boosted"] = time.time()
                c["by"] = "glitter"
                c["stacks"] = int(c.get("stacks", 0)) + 1
                self.e.log("Auto Field Boost: field boosted by glitter.")
        if not c.get("dice") and not c.get("glitter") and not c.get("booster"):
            c["enabled"] = False
