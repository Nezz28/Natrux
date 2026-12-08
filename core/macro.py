"""Moteur de Natrux : reprise fidèle de la boucle de Natro Macro
(reset → trajet → arroseur → motif → retour → conversion, collectes, boosters).
"""
import re
import threading
import time

from . import config as C
from . import natro, report, webhook
from .inputs import BTN_LEFT, code_of
from .bosses import BossManager
from .quests import QuestManager
from .screen import BagMeter
from .vision import Vision, find, template


class StopMacro(Exception):
    pass


class GatherInterrupt(Exception):
    pass


class CannonFailed(Exception):
    """Le bouton du canon reste introuvable : on passe à pied au lieu d'arrêter la macro."""


MIN_HOLD = 0.04          # durée minimale d'appui sur une touche (s)
SEND_RE = re.compile(r"\{([^}]+)\}|([\^!+#]?)([^{}])")


class Engine(threading.Thread):
    def __init__(self, cfg, kb, screen, log, status, job=None, on_finish=None, save_cfg=None,
                 wait_for_game=False):
        super().__init__(daemon=True)
        self.cfg = cfg
        self.kb = kb
        self.screen = screen
        self.vision = Vision(cfg, screen)
        self.log = log
        self.status = status
        self.job = job or Engine.main_loop
        self.on_finish = on_finish
        self.save_cfg = save_cfg or (lambda: None)
        self._stop_ev = threading.Event()
        self._run_ev = threading.Event()
        self._run_ev.set()
        self.clock = 0.0
        self.bag = None
        self.meter = BagMeter(cfg["bag"])
        self.hotbar_last = {}
        self.cycles = 0
        self.phase = ""
        self.stopped_by_user = False
        self.gather_check = None
        self._last_check = 0.0
        self.input_delay = 10            # ms entre deux touches (SendInput)
        self.shift_locked = False
        self.hive_down = False
        self.convert_gather_flag = False
        self.last_balloon = 0
        self.warned = set()
        self.just_converted = False
        self.quests = QuestManager(self)
        self.bosses = BossManager(self)
        self.stats = report.Stats()
        self.wait_for_game = wait_for_game
        self._down_at = {}

    # =============================================================== contrôle
    def stop(self):
        self.stopped_by_user = True
        self._stop_ev.set()
        self._run_ev.set()

    def toggle_pause(self):
        if self._run_ev.is_set():
            self._run_ev.clear()
        else:
            self._run_ev.set()

    @property
    def paused(self):
        return not self._run_ev.is_set()

    def check(self):
        if self._stop_ev.is_set():
            raise StopMacro()
        if not self._run_ev.is_set():
            held = set(self.kb.held)
            self.kb.release_all()
            self.status("Paused (F2 to resume)")
            self.log("Paused.")
            while not self._run_ev.wait(0.2):
                pass
            if self._stop_ev.is_set():
                raise StopMacro()
            for c in held:
                self.kb.down(c)
            self.log("Resumed.")
            self.status(self.phase)

    def wait(self, seconds):
        target = self.clock + max(seconds, 0.0)
        while True:
            self.check()
            if self.gather_check and self.clock - self._last_check >= 0.25:
                self._last_check = self.clock
                reason = self.gather_check()
                if reason:
                    raise GatherInterrupt(reason)
            remaining = target - self.clock
            if remaining <= 1e-4:
                self.clock = max(self.clock, target)
                return
            t0 = time.monotonic()
            time.sleep(min(0.01, remaining))
            self.clock += max(time.monotonic() - t0, 1e-5)

    # =============================================================== outil (clic)
    def start_autoclick(self):
        """Clic gauche en continu pendant la récolte (outil de collecte)."""
        if getattr(self, "_click_thread", None) and self._click_thread.is_alive():
            return
        self._click_stop = threading.Event()
        interval = max(int(self.cfg.get("click_interval_ms", 60)), 20) / 1000

        def loop(stop=self._click_stop):
            while not stop.is_set() and not self._stop_ev.is_set():
                if self._run_ev.is_set():          # pas de clic pendant la pause
                    self.kb.tap(BTN_LEFT, 0.02)
                stop.wait(interval)
        self._click_thread = threading.Thread(target=loop, daemon=True)
        self._click_thread.start()

    def stop_autoclick(self):
        ev = getattr(self, "_click_stop", None)
        if ev:
            ev.set()
        t = getattr(self, "_click_thread", None)
        if t and t is not threading.current_thread():
            t.join(0.5)
        self._click_thread = None

    # =============================================================== souris (pointeur absolu)
    def _screen_frac(self, x, y):
        size = self.vision.screen_size
        if size is None:
            self.frame()
            size = self.vision.screen_size
        if size is None:
            return None
        reg = self.vision.region()
        ox, oy = (reg[0], reg[1]) if reg else (0, 0)
        return (ox + x) / max(size[0] - 1, 1), (oy + y) / max(size[1] - 1, 1)

    def mouse_move(self, x, y):
        """Place la souris à (x, y) dans l'image du jeu."""
        self.check()
        frac = self._screen_frac(x, y)
        if frac is None or not self.kb.move_to(*frac):
            self.warn_once("pointer", "Virtual pointer unavailable: can't click in the game menus.")
            return False
        self.wait(0.04)
        return True

    def click_at(self, x, y):
        if self.mouse_move(x, y):
            self.wait(0.03)
            self.kb.click()
            self.wait(0.05)

    def scroll_at(self, x, y, notches):
        if self.mouse_move(x, y):
            for _ in range(abs(notches)):
                self.check()
                self.kb.wheel(1 if notches > 0 else -1)
                self.wait(0.05)

    def wait_game_loaded(self, timeout=240):
        """Attend que Bee Swarm soit chargé (barre Honey/Pollen visible en haut de l'écran)."""
        self.set_phase("Waiting for Roblox to load Bee Swarm…")
        start = time.time()
        while time.time() - start < timeout:
            self.wait(3)
            f = self.frame()
            if f is not None and self.vision.in_game(f):
                self.log("Bee Swarm is loaded.")
                self.wait(5)                     # le temps que le personnage apparaisse
                return True
            if not self.vision.available():
                self.log("No screen detection: waiting 60 s for the game to load.")
                self.wait(60)
                return True
        self.log("[!] Bee Swarm didn't load in time (4 min). Press F1 once it's loaded.")
        return False

    def debug_shot(self, name):
        """Enregistre ce que voit la macro (settings/debug_<nom>.png) pour comprendre un échec."""
        now = time.time()
        if now - getattr(self, "_last_debug", 0) < 20:
            return
        self._last_debug = now
        try:
            img = self.screen.grab()
            if img is not None:
                import os
                img.save(os.path.join(C.SETTINGS_DIR, f"debug_{name}.png"))
                self.log(f"(saved what the macro sees: settings/debug_{name}.png)")
        except Exception:  # noqa: BLE001
            pass

    def set_phase(self, text):
        self.phase = text
        self.status(text)

    def warn_once(self, key, msg):
        if key not in self.warned:
            self.warned.add(key)
            self.log("[!] " + msg)

    # =============================================================== touches
    def key(self, action):
        return code_of(self.cfg["keys"][action])

    def tap(self, action, hold=0.05):
        self.check()
        self.kb.tap(self.key(action), hold)

    def natro_vars(self, extra=None):
        k = self.cfg["keys"]
        method = self.cfg["move_method"]
        if method.lower() == "cannon" and getattr(self, "cannon_failed", False):
            method = "Walk"
        if method.lower() == "cannon" and not self.vision.available():
            self.warn_once("cannon", "The “Cannon” method needs screen capture: walking instead.")
            method = "Walk"
        v = {
            "FwdKey": k["forward"], "LeftKey": k["left"], "BackKey": k["back"], "RightKey": k["right"],
            "RotLeft": k["rot_left"], "RotRight": k["rot_right"], "RotUp": k["rot_up"],
            "RotDown": k["rot_down"], "ZoomIn": k["zoom_in"], "ZoomOut": k["zoom_out"],
            "SC_E": k["interact"], "SC_R": k["reset"], "SC_L": k["leave"], "SC_Esc": k["menu"],
            "SC_Enter": k["confirm"], "SC_LShift": k["shift"], "SC_Space": k["jump"],
            "SC_1": k["sprinkler"],
            "HiveSlot": int(self.cfg["hive_slot"]), "MoveMethod": method,
            "HiveBees": int(self.cfg["hive_bees"]), "KeyDelay": int(self.cfg["key_delay"]),
            "TCFBKey": k["forward"], "AFCFBKey": k["back"], "TCLRKey": k["left"], "AFCLRKey": k["right"],
            "size": 1, "reps": 1, "facingcorner": 0,
        }
        if extra:
            v.update(extra)
        return v

    def send_ahk(self, text, delay_ms, variables=None):
        """Interprète la syntaxe Send d'AutoHotkey : {key}, {key down}, {key up}, {key N}, texte."""
        variables = variables or {k.lower(): v for k, v in self.natro_vars().items()}
        gap = max(delay_ms, 5) / 1000
        for m in SEND_RE.finditer(text):
            self.check()
            if m.group(1) is not None:
                parts = m.group(1).split()
                name, arg = parts[0], (parts[1].lower() if len(parts) > 1 else "")
                if name.lower() == "click":
                    continue
                try:
                    code = natro.key_code(name, variables)
                except KeyError:
                    self.warn_once("key" + name, f"Unknown key in a Natro script: {name}")
                    continue
                if arg == "down":
                    self.kb.down(code)
                    self._down_at[code] = time.monotonic()
                elif arg == "up":
                    # Sous Sober, une touche lâchée moins de ~40 ms après avoir été appuyée peut ne
                    # pas compter (ex. « {E down}, 10 ms, {E up} » pour monter dans le canon).
                    held = time.monotonic() - self._down_at.pop(code, 0)
                    if held < MIN_HOLD:
                        self.wait(MIN_HOLD - held)
                    self.kb.up(code)
                else:
                    for _ in range(int(arg) if arg.isdigit() else 1):
                        self.kb.tap(code, MIN_HOLD)
                        self.wait(gap)
            else:
                ch = m.group(3)
                if ch.strip():
                    try:
                        self.kb.tap(natro.key_code(ch), MIN_HOLD)
                        self.wait(gap)
                    except KeyError:
                        pass

    def send_keys(self, text, delay_ms=None):
        self.send_ahk(text, self.input_delay if delay_ms is None else delay_ms)

    def k(self, action):
        """Nom AHK d'une touche (pour construire des chaînes send)."""
        return self.cfg["keys"][action]

    # =============================================================== déplacements
    def walk_time(self, tiles):
        """Walk() de Natro : 1 tuile = 4 studs, vitesse = vitesse du jeu (studs/s)."""
        speed = max(float(self.cfg["move_speed"]), 1.0)
        self.wait(max(4 * float(tiles) - 0.125, 0) / speed)

    def nm_walk(self, tiles, *actions):
        codes = [self.key(a) for a in actions]
        try:
            for c in codes:
                self.kb.down(c)
            self.walk_time(tiles)
        finally:
            for c in codes:
                self.kb.up(c)

    def nm_move(self, ms, *actions):
        """nm_Move de Natro (durée en ms, déjà corrigée par la vitesse)."""
        codes = [self.key(a) for a in actions]
        try:
            for c in codes:
                self.kb.down(c)
            self.wait(ms / 1000)
        finally:
            for c in codes:
                self.kb.up(c)

    def run_script(self, kind, name, extra=None):
        fn = natro.script(kind, name)
        if fn is None:
            self.log(f"Natro script not found: {kind}-{name}")
            return False
        ctx = natro.NatroCtx(self, self.natro_vars(extra))
        try:
            try:
                fn(ctx)
            except CannonFailed:
                self.cannon_failed = True
                self.log("[!] The cannon wasn't found 4 times in a row: walking instead for the rest of "
                         "this session (see settings/debug_cannon.png).")
                self.reset_character(convert=False)
                fn(natro.NatroCtx(self, self.natro_vars(extra)))
        finally:
            for a in ("forward", "back", "left", "right", "jump", "interact", "shift"):
                c = self.key(a)
                if c in self.kb.held:
                    self.kb.up(c)
        return True

    def play_path(self, name):
        """Trajet enregistré par l'utilisateur (remplace celui de Natro)."""
        data = C.load_path(name)
        if not data:
            return False
        start = self.clock
        pressed = set()
        try:
            for t, code, value in data["events"]:
                self.wait(t - (self.clock - start))
                if value:
                    self.kb.down(code)
                    pressed.add(code)
                else:
                    self.kb.up(code)
                    pressed.discard(code)
        finally:
            for c in pressed:
                self.kb.up(c)
        return True

    def goto_field(self, field):
        if self.cfg.get("use_custom_paths", True) and C.has_path(field):
            self.log(f"Custom path to {field}.")
            return self.play_path(field)
        return self.run_script("gtf", natro.path_id(field))

    # =============================================================== vision
    def frame(self):
        return self.vision.frame() if self.vision.available() else None

    def set_shift_lock(self, state):
        if bool(state) != self.shift_locked:
            self.tap("shift")
            self.shift_locked = bool(state)

    def goto_cannon(self, ctx):
        """nm_gotoCannon : avance jusqu'à voir le bouton du canon."""
        for attempt in range(4):
            self.kb.down(self.key("jump"))
            self.kb.down(self.key("right"))
            self.wait(0.1)
            self.kb.up(self.key("jump"))
            self.nm_walk(2, "right")
            self.nm_walk(1.5, "forward", "right")
            self.kb.down(self.key("right"))
            success = False
            t_end = self.clock + 10
            try:
                while self.clock < t_end:
                    f = self.frame()
                    if f is not None and self.vision.cannon(f):
                        success = True
                        break
                    self.wait(0.01)
            finally:
                self.kb.up(self.key("right"))
            if success:
                for i in range(1, 11):
                    if i == 10:
                        success = False
                        break
                    self.wait(0.5)
                    f = self.frame()
                    if f is not None and self.vision.cannon(f):
                        return
                    self.nm_walk(1.5, "left")
            self.log(f"Cannon not found (attempt {attempt + 1}), resetting again.")
            self.debug_shot("cannon")
            self.reset_character(convert=False)
            ctx.nm_gotoramp()
        raise CannonFailed()

    def detect_spawn(self):
        self.send_keys(f"{{{self.k('rot_down')} 11}}{{{self.k('rot_up')} 5}}")
        for _ in range(5):
            self.tap("zoom_in")
            self.wait(0.05)
        ok = False
        for _ in range(4):
            self.wait(0.25)
            f = self.frame()
            if f is not None and self.vision.spawn_visible(f):
                ok = True
                break
            self.send_keys(f"{{{self.k('rot_right')} 4}}")
        self.send_keys(f"{{{self.k('rot_up')} 2}}")
        for _ in range(5):
            self.tap("zoom_out")
            self.wait(0.05)
        return ok

    def set_hive_camera_direction(self, rotations=4):
        """Caméra dos à la ruche : d'abord par le mur de ruches (marche sous Sober), sinon comme Natro."""
        if self.face_away_from_hives():
            return True
        return self.set_hive_camera_direction_natro(rotations)

    def face_away_from_hives(self):
        """Tour complet par huitièmes : la direction avec le plus de « nid d'abeille » est le mur de
        ruches. On s'y tourne puis on fait demi-tour."""
        scores = []
        for _ in range(8):
            self.wait(0.3 + self.cfg["key_delay"] / 1000)
            f = self.frame()
            scores.append(self.vision.honeycomb(f) if f is not None else 0.0)
            self.send_keys(f"{{{self.k('rot_right')}}}")
        best = max(range(8), key=lambda i: scores[i])
        if scores[best] < 0.06 or scores[best] < 2 * sorted(scores)[len(scores) // 2]:
            self.log(f"Hive wall not clear enough (best {scores[best]:.0%}), trying Natro's method.")
            return False
        turn = (best + 4) % 8                    # après 8 crans on est revenu au départ
        if turn:
            self.send_keys(f"{{{self.k('rot_right')} {turn}}}")
        self.send_keys(f"{{{self.k('zoom_out')} 5}}", self.cfg["key_delay"])
        return True

    def set_hive_camera_direction_natro(self, rotations=4):
        if self.hive_down:
            self.tap("rot_down")
        maxindex = int(8 / rotations * 2)
        for i in range(1, maxindex + 1):
            self.wait(0.25 + self.cfg["key_delay"] / 1000)
            f = self.frame()
            if f is not None and self.vision.hive_visible(f):
                self.send_keys(f"{{{self.k('rot_right')} 4}}" + (f"{{{self.k('rot_up')}}}" if self.hive_down else ""))
                self.send_keys(f"{{{self.k('zoom_out')} 5}}", self.cfg["key_delay"])
                return True
            extra = ""
            if maxindex / 2 == i:
                self.hive_down = not self.hive_down
                extra = f"{{{self.k('rot_down') if self.hive_down else self.k('rot_up')}}}"
            self.send_keys(f"{{{self.k('rot_right')} {rotations}}}" + extra)
        return False

    def walk_slot_move(self, slot=None):
        names = {"Right": "right", "Left": "left", "Fwd": "forward", "Back": "back"}
        for dirs, dist in natro.SLOT_MOVE[int(slot or self.cfg["hive_slot"])]:
            self.nm_walk(dist, *[names[d] for d in dirs])

    # =============================================================== prise de ruche
    def raw_reset(self):
        """Échap + R + Entrée, sans réorienter la caméra (comme nm_claimHiveSlot)."""
        self.set_shift_lock(False)
        self.kb.release_all()
        self.press_reset()

    def press_reset(self):
        """Échap, R, Entrée, puis attente du respawn. Sous Sober le menu s'ouvre avec une
        animation : on laisse plus de temps entre les touches, et si le menu est resté
        ouvert (touches perdues), on le ferme et on recommence."""
        kd = (250 + self.cfg["key_delay"]) / 1000
        for attempt in range(3):
            self.tap("menu", 0.05)
            self.wait(kd + 0.35)
            self.tap("reset", 0.05)
            self.wait(kd + 0.25)
            self.tap("confirm", 0.05)
            self.wait(float(self.cfg["respawn_delay"]))
            f = self.frame() if self.vision.available() else None
            if f is None or not self.vision.esc_menu(f):
                return
            self.log("[!] The Roblox menu stayed open after the reset: closing it and trying again.")
            self.tap("menu", 0.05)
            self.wait(1)

    def claim_prompt(self):
        """Bouton « Claim Hive » (E) visible en haut de l'écran ?"""
        f = self.frame()
        if f is None:
            return False
        W = f.shape[1]
        area = self.vision.sub(f, W // 2 - 200, self.vision.oy(f), 400, 125)
        return find(area, template("claimhive"), 2) is not None

    def has_hive(self):
        """Après un reset : à sa ruche = on a une ruche ; au point de départ commun = pas de ruche."""
        self.raw_reset()
        f = self.frame()
        if f is None or self.vision.at_hive(f):
            return True
        return not self.detect_spawn()

    def _take(self, slot):
        self.tap("interact", 0.1)
        self.wait(1)
        old = int(self.cfg.get("hive_slot", 0))
        self.cfg["hive_slot"] = slot
        self.save_cfg()
        self.log(f"Claimed hive slot {slot}" + (f" (was {old} in the settings)." if old != slot else "."))
        return True

    def claim_hive(self):
        """nm_claimHiveSlot : prend la ruche choisie si elle est libre, sinon la première libre,
        et enregistre son numéro dans les réglages."""
        if not self.vision.available():
            self.warn_once("claim", "Claiming a hive needs screen detection.")
            return False
        preferred = int(self.cfg.get("hive_slot", 1))
        for attempt in range(3):
            self.set_phase(f"Claiming a hive (try {attempt + 1})")
            # 1) directement vers la ruche choisie
            self.raw_reset()
            self.send_keys(f"{{{self.k('zoom_out')} 8}}")
            self.walk_slot_move(preferred)
            self.wait(0.5)
            if self.claim_prompt():
                return self._take(preferred)
            # 2) on longe les ruches 1 → 6 et on prend la première libre
            self.raw_reset()
            self.send_keys(f"{{{self.k('zoom_out')} 8}}")
            self.walk_slot_move(1)
            for slot in range(1, 7):
                if slot > 1:
                    self.nm_walk(9.2, "left")
                self.wait(0.5)
                if self.claim_prompt():
                    return self._take(slot)
            self.log(f"No free hive found (try {attempt + 1}).")
        self.log("[!] Couldn't claim a hive: claim one yourself, then press F1 again.")
        return False

    # =============================================================== reset
    def reset_character(self, convert=True):
        """nm_Reset : Échap + R + Entrée, attente, orientation de la caméra (+ conversion)."""
        self.set_shift_lock(False)
        self.kb.release_all()
        for attempt in range(3):
            self.log("Resetting character.")
            self.press_reset()
            if not self.vision.available():
                rot = int(self.cfg.get("blind_reset_rotation", 0))
                if rot:
                    self.send_keys(f"{{{self.k('rot_right')} {rot}}}")
                if self.cfg.get("spawn_mode") == "spawn":
                    self.send_keys(f"{{{self.k('zoom_out')} 8}}")
                    self.walk_slot_move()
                else:
                    self.send_keys(f"{{{self.k('zoom_out')} 5}}", self.cfg["key_delay"])
                break
            f = self.frame()
            mode = self.cfg.get("spawn_mode", "auto")
            spawn = (mode == "spawn") or (mode == "auto" and f is not None
                                           and not self.vision.at_hive(f) and self.detect_spawn())
            if spawn:
                self.send_keys(f"{{{self.k('zoom_out')} 8}}")
                self.walk_slot_move()
                self.wait(0.5)
                break
            if self.set_hive_camera_direction(4):
                break
            self.log("Hive not detected after the reset, trying again.")
            self.debug_shot("hive")
        if convert:
            self.convert()

    # =============================================================== arroseur
    def set_sprinkler(self, field, loc, dist):
        stype = self.cfg["sprinkler_type"]
        if stype == "None":
            return
        flen, fwid = natro.FIELD_DIMS.get(field.lower(), (1500, 1500))
        flen, fwid = flen * dist / 10, fwid * dist / 10
        f = round(18 / float(self.cfg["move_speed"]), 2)
        if "Upper" in loc:
            self.nm_move(flen * f, "forward")
        elif "Lower" in loc:
            self.nm_move(flen * f, "back")
        if "Left" in loc:
            self.nm_move(fwid * f, "left")
        elif "Right" in loc:
            self.nm_move(fwid * f, "right")
        if loc == "Center":
            self.wait(1)
        if stype in ("Supreme", "Basic"):
            self.tap("sprinkler")
            return
        self.jump_delay = 200
        self.jump_sprinkler()
        if stype in ("Silver", "Golden", "Diamond"):
            self.nm_move(1000 * f, "back" if "Upper" in loc else "forward")
            self.wait(0.5)
            self.jump_sprinkler()
        if stype == "Silver":
            self.nm_move(1000 * f, "forward" if "Upper" in loc else "back")
        if stype in ("Golden", "Diamond"):
            self.nm_move(1000 * f, "right" if "Left" in loc else "left")
            self.wait(0.5)
            self.jump_sprinkler()
        if stype == "Golden":
            v = "forward" if "Upper" in loc else "back"
            h = "left" if "Left" in loc else "right"
            self.nm_move(1400 * f, v, h)
        if stype == "Diamond":
            self.nm_move(1000 * f, "forward" if "Upper" in loc else "back")
            self.wait(0.5)
            self.jump_sprinkler()
            self.nm_move(1000 * f, "left" if "Left" in loc else "right")

    def jump_sprinkler(self):
        jd = getattr(self, "jump_delay", 200)
        for _ in range(3):
            self.kb.down(self.key("jump"))
            self.wait(jd / 1000)
            self.tap("sprinkler", 0.03)
            self.kb.up(self.key("jump"))
            self.wait(0.5)
            res = None
            f = self.frame()
            if f is not None:
                res = self.vision.sprinkler_jump(f)
            if res == "standing":
                jd = max(jd - 50, 100)
            elif res == "thisclose":
                jd = min(jd + 50, 500)
            self.wait(max(600 - jd, 0) / 1000)
            if res is None:
                break
        self.jump_delay = jd

    # =============================================================== sac
    def _bag_monitor(self):
        while not self._stop_ev.is_set():
            interval = max(float(self.cfg.get("bag_check_interval_s", 1)), 0.3)
            if self._run_ev.is_set():
                pct = None
                method = self.cfg.get("bag_method", "natro")
                if method != "off":
                    f = self.vision.frame()
                    if f is not None:
                        if method == "natro":
                            pct = self.vision.bag_natro(f)
                        elif self.meter.ready():
                            from PIL import Image
                            pct = self.meter.percent(Image.fromarray(f.astype("uint8")))
                if pct is not None:
                    self.bag = (pct, time.time())
            self._stop_ev.wait(interval)

    def bag_percent(self):
        if self.bag and time.time() - self.bag[1] < 10:
            return self.bag[0]
        return None

    def bag_enabled(self):
        if self.cfg.get("bag_method") == "off" or not self.vision.available():
            return False
        return self.cfg.get("bag_method") == "natro" or self.meter.ready()

    # =============================================================== barre d'objets
    def hotbar_tick(self):
        now = self.clock
        for item in self.cfg["hotbar"]:
            if not item.get("enabled"):
                continue
            slot = item["slot"]
            last = self.hotbar_last.get(slot)
            if last is None or now - last >= float(item["interval_s"]):
                self.hotbar_last[slot] = now
                self.tap(f"slot{slot}")

    # =============================================================== récolte
    def gather(self, slot):
        """nm_GoGather (sans planteurs ni chasse aux boosts ; le champ peut venir d'une quête)."""
        field = slot["field"]
        self.reset_character(convert=True)
        self.set_phase(f"Going to {field}")
        if not self.goto_field(field):
            return
        self.just_converted = False
        self.set_phase(f"Gathering: {field}")
        self.log(f"Gathering at {field} — {slot['pattern']} {slot['size']} x{slot['width']}, "
                 f"sprinkler {slot['sprinkler_loc']} {slot['sprinkler_dist']}.")
        self.set_sprinkler(field, slot["sprinkler_loc"], int(slot["sprinkler_dist"]))
        rot_dir, rot_n = slot.get("rotate_dir", "None"), int(slot.get("rotate_times", 1))
        if rot_dir != "None":
            self.send_keys(f"{{{self.k('rot_left' if rot_dir == 'Left' else 'rot_right')} {rot_n}}}")
        facing = 0
        loc = slot["sprinkler_loc"]
        if ((field == "Pine Tree" and loc in ("Upper", "Upper Left") and rot_dir == "Left" and rot_n == 1)
                or (field == "Pineapple" and loc == "Upper Left" and rot_dir == "Left" and rot_n == 1)
                or (field == "Spider" and loc in ("Upper", "Upper Left") and rot_dir == "Left" and rot_n == 1)):
            facing = 1
        k = self.cfg["keys"]
        tcfb, afcfb = (k["back"], k["forward"]) if slot["invert_fb"] else (k["forward"], k["back"])
        tclr, afclr = (k["right"], k["left"]) if slot["invert_lr"] else (k["left"], k["right"])
        extra = {"size": natro.SIZES.get(slot["size"], 1), "reps": int(slot["width"]), "facingcorner": facing,
                 "TCFBKey": tcfb, "AFCFBKey": afcfb, "TCLRKey": tclr, "AFCLRKey": afclr,
                 "FieldName": field, "FieldPattern": slot["pattern"]}
        if slot.get("shiftlock"):
            self.set_shift_lock(True)
        start = self.clock
        limit = float(slot["gather_minutes"]) * 60
        pack = float(slot["bag_percent"])

        def check():
            self.hotbar_tick()
            if self.clock - start >= limit:
                return "Time's up"
            if self.bosses.mondo_due():
                return "Mondo Chick is out"
            pct = self.bag_percent()
            if pct is not None and pct >= pack - 2:
                return f"Bag at {pct} %"
            return None

        reason = "Time's up"
        no_interrupt = False
        try:
            fn_src = open(natro.os.path.join(natro.NATRO_DIR, "patterns", slot["pattern"] + ".ahk"),
                          encoding="utf-8-sig").read()
            no_interrupt = ";@NoInterrupt" in fn_src
        except OSError:
            pass
        tool = self.cfg.get("tool_mode", "Click")
        drift = (slot.get("drift_comp") and self.vision.available()
                 and self.cfg.get("sprinkler_type") == "Supreme" and slot["pattern"] != "Stationary")
        if slot.get("drift_comp") and self.cfg.get("sprinkler_type") != "Supreme":
            self.warn_once("drift", "Drift compensation needs the Supreme Saturator (Hive → Sprinkler).")
        try:
            while self.clock - start < limit:
                if tool == "Hold":
                    self.kb.down(BTN_LEFT)
                elif tool == "Click":
                    self.start_autoclick()
                self.gather_check = None if no_interrupt else check
                try:
                    self.run_script("pattern", slot["pattern"], extra)
                    if drift:
                        self.drift_compensation()
                finally:
                    self.gather_check = None
                    self.stop_autoclick()
                    self.kb.up(BTN_LEFT)
                r = check()
                if r:
                    reason = r
                    break
        except GatherInterrupt as gi:
            reason = str(gi)
        finally:
            self.stop_autoclick()
            self.kb.up(BTN_LEFT)
            self.gather_check = None
        self.kb.release_all()
        self.log(f"Gathering finished ({reason}).")
        self.set_shift_lock(False)
        if rot_dir != "None":
            self.send_keys(f"{{{self.k('rot_right' if rot_dir == 'Left' else 'rot_left')} {rot_n}}}")
        self.convert_gather_flag = True
        if slot.get("return_type", "Walk") == "Walk":
            # le trajet de retour de Natro part du champ : si le motif nous a fait dériver
            # (ou sortir du champ), on revient d'abord sur l'arroseur
            if self.cfg.get("sprinkler_type") == "Supreme" and self.vision.available():
                self.set_phase("Back to the sprinkler")
                self.drift_compensation()
            self.set_phase("Returning to hive")
            if self.run_script("wf", natro.path_id(field)):
                self.find_hive_slot()
                return
        self.reset_character(convert=True)

    def drift_compensation(self):
        """nm_fieldDriftCompensation de Natro : si le Supreme Saturator n'est plus au milieu de
        l'écran, on marche vers lui jusqu'à ce qu'il y revienne (6 s au plus). Le joueur reste
        ainsi au centre de son champ au lieu de dériver au fil des passages du motif."""
        f = self.frame()
        if f is None:
            return
        H, W = f.shape[:2]
        left, right, up, down = W / 2.14, W / 1.88, H / 2.14, H / 1.88
        pos = self.vision.locate_sprinkler(f)
        if pos is None:
            return
        x, y = pos
        if left <= x <= right and up <= y <= down:
            return
        held = {}
        if x < left:
            held["h"] = "left"
        elif x > right:
            held["h"] = "right"
        if y < up:
            held["v"] = "forward"
        elif y > down:
            held["v"] = "back"
        for a in held.values():
            self.kb.down(self.key(a))
        t0 = self.clock
        try:
            while held and self.clock - t0 < 6:
                if held.get("h") == "left" and x >= left or held.get("h") == "right" and x <= right:
                    self.kb.up(self.key(held.pop("h")))
                if held.get("v") == "forward" and y >= up or held.get("v") == "back" and y <= down:
                    self.kb.up(self.key(held.pop("v")))
                if not held:
                    break
                self.wait(0.02)
                f = self.frame()
                pos = self.vision.locate_sprinkler(f) if f is not None else None
                if pos is None:                      # perdu de vue : on attend un peu (0,5 s)
                    for a in held.values():
                        self.kb.up(self.key(a))
                    for _ in range(25):
                        self.wait(0.02)
                        f = self.frame()
                        pos = self.vision.locate_sprinkler(f) if f is not None else None
                        if pos is not None:
                            break
                    if pos is None:
                        return
                    for a in held.values():
                        self.kb.down(self.key(a))
                x, y = pos
        finally:
            for a in ("left", "right", "forward", "back"):
                self.kb.up(self.key(a))

    def find_hive_slot(self):
        """nm_findHiveSlot : longe les ruches jusqu'à voir « Make Honey », puis convertit."""
        if not self.vision.available():
            slot = int(self.cfg["hive_slot"])
            if slot != 3:
                self.nm_walk(9.2 * slot - 4, "left")
            self.convert(blind=True)
            return
        confirmed = False
        f = self.frame()
        if f is not None and self.vision.confirm_at_hive(f):
            confirmed = True
        else:
            try:
                self._arrival = self.screen.grab()     # où le trajet de retour nous a laissés
            except Exception:  # noqa: BLE001
                self._arrival = None
            self.kb.down(self.key("left"))
            try:
                end = self.clock + 15
                while self.clock < end:
                    f = self.frame()
                    if f is not None and self.vision.confirm_at_hive(f):
                        confirmed = True
                        break
                    self.wait(0.01)
            finally:
                self.kb.up(self.key("left"))
        if confirmed:
            for i in range(1, 11):
                if i == 10:
                    confirmed = False
                    break
                self.wait(0.5)
                f = self.frame()
                if f is not None and self.vision.confirm_at_hive(f):
                    self.convert()
                    return
                self.nm_walk(1.5, "right")
        self.log("Hive not found while walking: resetting.")
        img = getattr(self, "_arrival", None)
        if img is not None:
            try:
                import os
                img.save(os.path.join(C.SETTINGS_DIR, "debug_walkback.png"))
                self.log("(saved where the walk back ended: settings/debug_walkback.png)")
            except Exception:  # noqa: BLE001
                pass
        self.reset_character(convert=True)

    # =============================================================== conversion
    def convert(self, blind=None):
        """nm_convert : E sur la ruche, attente du sac vide, puis ballon si demandé."""
        use_vision = self.vision.available() if blind is None else not blind
        if not use_vision and self.just_converted:
            return                      # rien récolté depuis la dernière conversion
        if use_vision:
            f = self.frame()
            if f is None or not self.vision.e_prompt(f):
                self.log("No “Make Honey” button visible: not converting.")
                return
            if self.vision.make_honey(f):
                self.tap("interact", 0.1)
        else:
            self.tap("interact", 0.1)
        self.set_phase("Converting bag")
        start = self.clock
        balloon_done = False
        bag_known = self.bag_enabled()
        pct = self.bag_percent()
        if not use_vision and not bag_known:
            self.wait(float(self.cfg.get("convert_blind_s", 60)))
        elif not bag_known or pct is None or pct > 0:
            zero = 0
            while self.clock - start < float(self.cfg["convert_max_s"]):
                self.wait(1)
                pct = self.bag_percent()
                if pct is not None:
                    self.status(f"Converting — bag {pct} %")
                if use_vision:
                    f = self.frame()
                    if f is not None:
                        if self.vision.make_honey(f):
                            self.tap("interact", 0.1)
                        if not self.vision.e_prompt(f):
                            break
                        if self.vision.balloon(f):
                            balloon_done = True
                            break
                if bag_known:
                    zero = zero + 1 if pct == 0 else 0
                    if zero >= 2:
                        break
        self.log(f"Bag converted ({int(self.clock - start)} s).")
        mode = self.cfg.get("convert_balloon", "Gather")
        now = time.time()
        want = (mode == "Always"
                or (mode == "Every" and now - self.last_balloon > float(self.cfg["convert_mins"]) * 60)
                or (mode == "Gather" and (self.convert_gather_flag or now - self.last_balloon > 2700)))
        if want and use_vision:
            self.convert_gather_flag = False
            if not balloon_done:
                self.set_phase("Converting balloon")
                b0 = self.clock
                while self.clock - b0 < 600:
                    self.wait(1)
                    f = self.frame()
                    if f is None:
                        continue
                    if self.vision.make_honey(f):
                        self.tap("interact", 0.1)
                    if not self.vision.e_prompt(f) or self.vision.balloon(f):
                        break
            self.last_balloon = time.time()
            self.log("Balloon converted.")
        elif want:
            self.warn_once("balloon", "Skipping the balloon (needs screen detection).")
        self.wait(float(self.cfg.get("convert_extra_s", 0)))
        self.just_converted = True

    # =============================================================== collectes
    def press_e_if_prompt(self):
        if self.vision.available():
            f = self.frame()
            if f is None or not self.vision.e_button_high(f):
                return False
        self.tap("interact", 0.1)
        self.wait(0.5)
        return True

    def do_collects(self):
        for cid, name, cooldown in natro.COLLECTS:
            st = self.cfg["collects"].get(cid, {})
            if not st.get("enabled") or time.time() - st.get("last", 0) <= cooldown:
                continue
            if cid == "royaljellydis" and self.natro_vars()["MoveMethod"].lower() == "walk":
                self.warn_once("rj", "Royal Jelly Dispenser needs the “Cannon” method.")
                continue
            for attempt in range(2):
                self.reset_character(convert=True)
                self.set_phase(f"Collecting: {name}" + (" (attempt 2)" if attempt else ""))
                self.run_script("gtc", cid)
                if cid == "gluedis":
                    self.wait(0.5)
                    self.nm_walk(6, "forward")
                    self.wait(0.5)
                if self.press_e_if_prompt():
                    self.log(f"Collected: {name}.")
                    break
            st["last"] = time.time()
            self.cfg["collects"][cid] = st
            self.save_cfg()
        for c in self.cfg.get("custom_collects", []):
            if not c.get("enabled") or not C.has_path(c["name"]):
                continue
            if time.time() - c.get("last", 0) < float(c.get("cooldown_min", 60)) * 60:
                continue
            self.set_phase(f"Collecting: {c['name']}")
            self.reset_character(convert=True)
            self.play_path(c["name"])
            self.wait(1)
            c["last"] = time.time()
            self.save_cfg()

    def do_boosters(self):
        for bid, name, cooldown, after in natro.BOOSTERS:
            st = self.cfg["boosters"].get(bid, {})
            if not st.get("enabled") or time.time() - st.get("last", 0) <= cooldown:
                continue
            self.use_booster(bid)

    def booster_ready(self, bid):
        cooldown = next(b[2] for b in natro.BOOSTERS if b[0] == bid)
        return time.time() - self.cfg["boosters"].get(bid, {}).get("last", 0) > cooldown

    def use_booster(self, bid):
        _, name, cooldown, after = next(b for b in natro.BOOSTERS if b[0] == bid)
        st = self.cfg["boosters"].setdefault(bid, {"enabled": False, "last": 0})
        for attempt in range(2):
            self.reset_character(convert=False)
            self.set_phase(f"Booster: {name}")
            self.run_script("gtb", bid)
            if self.press_e_if_prompt():
                self.wait(0.5)
                self.log(f"{name} used.")
                self.nm_walk(8, after.lower())
                if bid == "red":
                    self.nm_move(2000 * round(18 / float(self.cfg["move_speed"]), 3), "forward", "right")
                break
        st["last"] = time.time()
        self.cfg["boosters"][bid] = st
        self.save_cfg()

    # =============================================================== boucle
    def sample_honey(self):
        """Lit le compteur de miel du jeu (OCR) pour le miel par heure. Sans tesseract : rien."""
        if not self.vision.available() or not report.ocr_available():
            return
        f = self.frame()
        if f is None:
            return
        try:
            from PIL import Image
            self.stats.add_honey(report.read_honey(Image.fromarray(f.clip(0, 255).astype("uint8"))))
        except Exception:  # noqa: BLE001
            pass

    def main_loop(self):
        slots = [s for s in self.cfg["field_slots"] if s.get("enabled")]
        if not slots:
            self.log("No field enabled.")
            return
        if self.vision.available():
            f = self.vision.frame()
            lat = self.vision.last_grab_s or 0
            if f is None:
                self.log(f"[!] Screen capture failed ({self.screen.backend}: {self.screen.last_error}): blind mode.")
                self.vision.forced_off = True
            else:
                self.log(f"Screen detection on ({self.screen.backend}, {lat:.2f} s per capture).")
                if self.screen.note():
                    self.log(f"[!] Capture: {self.screen.note()}")
                if lat > 0.6:
                    self.log("[!] Slow capture: cannon and hive detection will be less accurate.")
        else:
            self.log("No screen detection: blind mode (fixed timings).")
        if self.cfg.get("auto_claim_hive", True) and self.vision.available():
            self.set_phase("Checking your hive")
            if not self.has_hive():
                self.log("You don't have a hive yet: claiming one.")
                if not self.claim_hive():
                    return
        self.sample_honey()
        if self.bag_enabled():
            threading.Thread(target=self._bag_monitor, daemon=True).start()
        webhook.send(self.cfg.get("webhook_url"), "🐝 Natrux started.")
        while True:
            for slot in slots:
                if self.bosses.mondo_due():
                    self.bosses.mondo()
                self.do_collects()
                self.bosses.run_due()
                self.do_boosters()
                self.gather(self.quests.next_slot() or slot)
                self.cycles += 1
                self.stats.cycles = self.cycles
                self.log(f"Cycle {self.cycles} done.")
                self.sample_honey()
                webhook.send(self.cfg.get("webhook_url"), f"🍯 Cycle {self.cycles} done ({slot['field']}).")

    def run(self):
        try:
            if self.wait_for_game and not self.wait_game_loaded():
                return
            if self.job is Engine.main_loop:
                delay = float(self.cfg.get("start_delay_s", 3))
                if delay:
                    self.set_phase(f"Starting in {delay:.0f} s — bring Roblox to the front")
                    self.wait(delay)
            self.job(self)
        except StopMacro:
            pass
        except Exception as exc:  # noqa: BLE001
            if type(exc).__name__ in ("ConnectionClosedError", "BrokenPipeError", "ConnectionResetError"):
                self.log("The game screen was closed (gamescope stopped): macro stopped.")
                return
            import traceback
            self.log(f"Error: {exc}")
            self.log(traceback.format_exc(limit=3))
        finally:
            self.gather_check = None
            self.kb.release_all()
            self._stop_ev.set()
            if self.job is Engine.main_loop:
                webhook.send(self.cfg.get("webhook_url"), "⏹ Natrux stopped.")
            if self.on_finish:
                self.on_finish(self)
