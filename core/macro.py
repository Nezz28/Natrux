"""Moteur de Natrux : reprise fidèle de la boucle de Natro Macro
(reset → trajet → arroseur → motif → retour → conversion, collectes, boosters).
"""
import collections
import math
import re
import threading
import time

from . import config as C
from . import vision as vision_mod
from . import buffbar, bugrun, planters, extras, machines, memorymatch, movespeed, natro, night, report, statmon, webhook
from .inputs import BTN_LEFT, code_of
from .bosses import BossManager
from .quests import QuestManager
from .screen import BagMeter
from .vision import Vision, find, template


class StopMacro(Exception):
    pass


class GatherInterrupt(Exception):
    pass


class Disconnected(Exception):
    """Roblox affiche sa fenêtre d'erreur (déconnecté, expulsé, inactif…)."""


class CannonFailed(Exception):
    """Le bouton du canon reste introuvable : on passe à pied au lieu d'arrêter la macro."""


MIN_HOLD = 0.04            # durée minimale d'appui sur une touche (s)
CAMERA_GAP = 0.15          # s entre deux rotations de caméra (Natro : SetKeyDelay 150 dans ses trajets)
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
        self._t0 = time.monotonic()
        self._paused_total = 0.0
        self.bag = None
        self.meter = BagMeter(cfg["bag"])
        self.hotbar_last = {}
        self.you_died = False                 # Natro : youDied (nm_deathCheck)
        self.reset_time = 0.0                 # Natro : resetTime
        self._last_death = 0.0
        self._gathering = False
        self._bag_prev = None
        self._recent_frames = collections.deque(maxlen=4)   # dernières images, pour les preuves (voir _death_check)
        self._bag_empty_at = 0.0
        self.cycles = 0
        self.phase = ""
        self._cat, self._cat_t, self.spent = "other", 0.0, {}    # où passe le temps (voir cycle_summary)
        self._at_spawn = False                # on vient de réapparaître à sa ruche, sans avoir bougé
        self.stopped_by_user = False
        self.gather_check = None
        self._last_check = 0.0
        self.input_delay = 10            # ms entre deux touches (SendInput)
        self.shift_locked = False
        self.hive_down = False
        # comme HiveConfirmed dans Natro : on sait qu'on est devant sa ruche (après un reset
        # réussi ou un retour à pied qui a trouvé « Make Honey »). Tant que c'est vrai, un reset
        # ne sert à rien : on le saute. Tout trajet (run_script / play_path) le remet à faux.
        self.hive_confirmed = False
        self.convert_gather_flag = False
        self.last_balloon = 0
        self.warned = set()
        self.just_converted = False
        self.quests = QuestManager(self)
        self.bosses = BossManager(self)
        self.stats = report.Stats()
        self.afb = machines.FieldBoost(self)
        self.bugrun = bugrun.BugRun(self)
        self.planters = planters.Planters(self)
        self.night = night.Night(self)
        self.quest_mobs = set()               # monstres demandés par une quête
        self.wait_for_game = wait_for_game
        self._down_at = {}
        self._speed_note = (None, 0.0)          # derniers buffs de vitesse signalés dans le journal
        self._buffs_saved = False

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
    def clock(self):
        """Temps réel écoulé depuis le départ, pauses exclues. (Avant, seul le temps passé à
        dormir comptait : pendant la lecture de l'écran les touches restaient appuyées sans que
        ce temps soit compté, et le joueur allait plus loin que prévu.)"""
        return time.monotonic() - self._t0 - self._paused_total

    @property
    def paused(self):
        return not self._run_ev.is_set()

    def check(self):
        if self._stop_ev.is_set():
            raise StopMacro()
        if getattr(self, "disconnect_seen", False):
            raise Disconnected()
        if not self._run_ev.is_set():
            held = set(self.kb.held)
            self.kb.release_all()
            self.status("Paused (F2 to resume)")
            self.log("Paused.")
            p0 = time.monotonic()
            while not self._run_ev.wait(0.2):
                pass
            self._paused_total += time.monotonic() - p0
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
            # la vérification (sac, hotbar) prend du temps, touches appuyées : pas juste avant la fin
            if (self.gather_check and self.clock - self._last_check >= 0.25
                    and target - self.clock > 0.15):
                self._last_check = self.clock
                reason = self.gather_check()
                if reason:
                    raise GatherInterrupt(reason)
            remaining = target - self.clock
            if remaining <= 1e-4:
                return
            time.sleep(min(0.01, remaining))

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

    def on_help_button(self, x, y):
        """Jamais de clic sur le « ? » en haut à droite (il ouvre le tutoriel, qui cache tout) ni sur
        le bouton de l'événement au bord droit (Beesmas)."""
        size = self.vision.screen_size
        if size is None:
            return False
        reg = self.vision.region()
        W = reg[2] - reg[0] if reg else size[0]
        H = reg[3] - reg[1] if reg else size[1]
        return vision_mod.help_button(x, y, W, 22, H)

    def click_at(self, x, y):
        if not self.on_help_button(x, y) and self.mouse_move(x, y):
            self.wait(0.03)
            self.kb.click()
            self.wait(0.05)

    def scroll_at(self, x, y, notches, pause=0.05):
        if self.mouse_move(x, y):
            for _ in range(abs(notches)):
                self.check()
                self.kb.wheel(1 if notches > 0 else -1)
                if pause:
                    self.wait(pause)

    def alert(self, message):
        """Message Discord qui te mentionne (Settings → General → Discord)."""
        webhook.ping(self.cfg.get("webhook_url"), self.cfg.get("discord_user_id"), message)

    def start_disconnect_watch(self):
        """Toutes les 5 s, à part (sans gêner les déplacements) : la fenêtre d'erreur de Roblox
        (Disconnected, AFK…) est-elle affichée ? Reconnue par ses couleurs (boîte gris foncé avec
        un bouton blanc), et par son texte avec tesseract toutes les 20 s. Deux fois de suite → on
        arrête la macro pour rejoindre le serveur."""
        if not self.vision.available():
            return
        from .vision import roblox_error_dialog
        self.disconnect_seen = False
        ocr = report.ocr_available()

        def watch():
            hits, n = 0, 0
            while not self._stop_ev.wait(5):
                n += 1
                try:
                    f = self.vision.frame()
                    if f is None:
                        continue
                    seen = roblox_error_dialog(f)
                    txt = ""
                    if not seen and ocr and n % 4 == 0:
                        from PIL import Image
                        H, W = f.shape[:2]
                        crop = f[H // 5:4 * H // 5, W // 4:3 * W // 4].clip(0, 255).astype("uint8")
                        txt = report.ocr_text(Image.fromarray(crop), 6).lower()
                        button = any(w in txt for w in ("reconnect", "leave"))
                        reason = any(w in txt for w in ("disconnect", "error code", "kicked", "idle",
                                                        "lost connection", "shut down", "connection"))
                        seen = button and reason
                except Exception:  # noqa: BLE001
                    continue
                hits = hits + 1 if seen else 0
                if hits >= 2:
                    if not txt and ocr:                # pourquoi ? (« idle 20 minutes » = kick AFK)
                        try:
                            from PIL import Image
                            H, W = f.shape[:2]
                            crop = f[H // 5:4 * H // 5, W // 8:7 * W // 8].clip(0, 255).astype("uint8")
                            txt = report.ocr_text(Image.fromarray(crop), 6).lower()
                        except Exception:  # noqa: BLE001
                            txt = ""
                    self.disconnect_kind = "afk" if ("idle" in txt or "afk" in txt) else "disconnect"
                    self.disconnect_seen = True
                    return
        threading.Thread(target=watch, daemon=True).start()

    def wait_game_loaded(self, timeout=240):
        """Attend que Bee Swarm soit chargé (barre Honey/Pollen visible en haut de l'écran)."""
        self.set_phase("Waiting for Roblox to load Bee Swarm…")
        self.log("Waiting for Bee Swarm to load… (already in the game? press F1 or Start to go now)")
        self.skip_wait = False
        start, shot = time.time(), 0
        while time.time() - start < timeout:
            for _ in range(6):
                self.wait(0.5)
                if self.skip_wait:
                    self.log("Starting now (F1).")
                    return True
            f = self.frame()
            if f is not None and self.vision.in_game(f):
                self.log("Bee Swarm is loaded.")
                self.wait(5)                     # le temps que le personnage apparaisse
                return True
            if time.time() - start > 30 * (shot + 1):   # pour comprendre ce que voit la macro
                shot += 1
                self.log("Still not seeing the Honey/Pollen bar at the top of the game screen.")
                self.debug_shot("loading")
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

    def spend(self, cat):
        """Le temps qui suit compte pour `cat` (résumé de fin de cycle)."""
        now = self.clock
        self.spent[self._cat] = self.spent.get(self._cat, 0.0) + now - self._cat_t
        self._cat, self._cat_t = cat, now

    CATS = (("gathering", "field"), ("converting", "converting"), ("going to", "traveling"),
            ("returning", "traveling"), ("back to", "traveling"), ("planters", "planters"),
            ("collecting", "collecting"), ("looting", "collecting"), ("booster", "boosters"))

    def cycle_summary(self):
        """« 9 min 50 s in the field, 45 s elsewhere (converting 20 s, …) » depuis le dernier appel."""
        self.spend(self._cat)
        spent, self.spent = self.spent, {}
        field = spent.pop("field", 0.0)
        rest = sorted(((v, k) for k, v in spent.items() if v >= 1), reverse=True)
        total = sum(spent.values())
        return (f"{int(field) // 60} min {int(field) % 60:02d} s in the field, {total:.0f} s elsewhere"
                + (f" ({', '.join(f'{k} {v:.0f} s' for v, k in rest)})" if rest else ""))

    def set_phase(self, text):
        self.phase = text
        self.status(text)
        low = text.lower()
        self.spend(next((cat for start, cat in self.CATS if low.startswith(start)), "other"))
        self.stats.set_activity("gather" if low.startswith("gathering")
                                else "convert" if low.startswith("converting") else "other")

    # =============================================================== Discord
    def wh_status(self, text, color=webhook.GRAY, screen=False, honey_bar=False):
        """Message d'état sur Discord (si activé), avec une capture du jeu ou du compteur de miel."""
        url = self.cfg.get("webhook_url")
        if not url or not self.cfg.get("webhook_events", True):
            return
        image = None
        if (screen and self.cfg.get("webhook_screens", True)) or honey_bar:
            try:
                f = self.frame()
                if f is not None:
                    from PIL import Image
                    img = Image.fromarray(f[..., :3].clip(0, 255).astype("uint8"))
                    if honey_bar:                      # « Honey … / Pollen … » en haut de l'écran
                        W, oy = img.width, self.vision.oy(f)
                        img = img.crop((W // 2 - 302, max(oy - 4, 0), W // 2 + 300, oy + 37))
                        img = img.resize((img.width * 2, img.height * 2), Image.LANCZOS)
                    else:
                        img = img.resize((min(img.width, 960), round(img.height * min(img.width, 960) / img.width)))
                    image = report.png(img)
            except Exception:  # noqa: BLE001
                image = None
        webhook.status(url, text, color, image)

    last_hourly = None

    def send_hourly_report(self, manual=False):
        url = self.cfg.get("webhook_url")
        if not url:
            return
        from . import hourly
        now = time.time()
        a = max(self.stats.start, now - 3600)
        try:
            png = statmon.render(self.stats, a, now, "v" + str(getattr(self, "version", "")),
                                 "built-in digits" + (" + tesseract" if report.ocr_available() else ""),
                                 planters=self.cfg.get("planters_state"))
        except Exception as exc:  # noqa: BLE001
            self.log(f"[!] Couldn't draw the hourly report: {exc}")
            return
        title = "Report" if manual else "Hourly Report"
        webhook.send_embed(url, f"[{time.strftime('%H:%M:%S')}] {title}", hourly.fields_line(self.stats),
                           color=0xC026D3, images=[("report.png", png)])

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
                    # Sous Sober, deux rotations de caméra trop rapprochées : la 2e est perdue
                    cam = code in self.camera_codes()
                    g = max(gap, CAMERA_GAP) if cam else gap
                    if cam:
                        self.dlog(f"Camera: {name} ×{int(arg) if arg.isdigit() else 1}")
                    for _ in range(int(arg) if arg.isdigit() else 1):
                        self.kb.tap(code, MIN_HOLD)
                        self.wait(g)
            else:
                ch = m.group(3)
                if ch.strip():
                    try:
                        self.kb.tap(natro.key_code(ch), MIN_HOLD)
                        self.wait(gap)
                    except KeyError:
                        pass

    # --------------------------------------------------------------- enregistrement de débogage
    def record_start(self, name, seconds=90):
        """Enregistre l'écran du jeu (2 images/s, en petit) dans settings/debug_<name>.gif, pour
        voir après coup où un trajet ou un motif est parti de travers."""
        self.record_stop()
        stop = threading.Event()
        frames = []

        def worker():
            end = time.monotonic() + seconds
            while not stop.is_set() and time.monotonic() < end:
                try:
                    img = self.screen.grab()
                    if img is not None:
                        frames.append(img.convert("RGB").resize((480, 270)))
                except Exception:  # noqa: BLE001
                    pass
                stop.wait(0.5)
        th = threading.Thread(target=worker, daemon=True)
        self._rec = (name, stop, frames, th)
        th.start()

    def record_stop(self, keep=True):
        rec = getattr(self, "_rec", None)
        self._rec = None
        if not rec:
            return None
        name, stop, frames, th = rec
        stop.set()
        th.join(1)
        if not keep or not frames:
            return None
        path = C.os.path.join(C.SETTINGS_DIR, f"debug_{name}.gif")
        try:
            frames = list(frames)
            frames[0].save(path, save_all=True, append_images=frames[1:], duration=500, loop=0,
                           optimize=False)
        except Exception as exc:  # noqa: BLE001
            self.log(f"[!] Could not save settings/debug_{name}.gif: {type(exc).__name__}: {exc}")
            return None
        return path

    def dlog(self, msg):
        """Journal détaillé (Settings → Log → Detailed log) : chaque étape, pour comprendre."""
        if self.cfg.get("detailed_log", True):
            self.log("· " + msg)

    def camera_codes(self):
        codes = set()
        for a in ("rot_left", "rot_right", "rot_up", "rot_down"):
            try:
                codes.add(self.key(a))
            except Exception:  # noqa: BLE001
                pass
        return codes

    def send_keys(self, text, delay_ms=None):
        self.send_ahk(text, self.input_delay if delay_ms is None else delay_ms)

    def k(self, action):
        """Nom AHK d'une touche (pour construire des chaînes send)."""
        return self.cfg["keys"][action]

    # =============================================================== déplacements
    def walk_time(self, tiles, haste_cap=0):
        """Walk() de Natro : 1 tuile = 4 studs. Comme le « NewWalk » de Natro, la vitesse est relue
        pendant la marche (haste, coconut haste, haste+, ours, oil, smoothie) : avec des buffs on
        va plus vite, donc on marche moins longtemps, sinon on sort du champ ou on rate le trajet."""
        base = max(float(self.cfg["move_speed"]), 1.0)
        target = 4 * float(tiles)
        if not self.speed_correction():
            self.wait(max(target - 0.125, 0) / base)
            return
        dist = 0.125
        v, t = self.current_speed(haste_cap), self.clock
        while dist < target:
            left = (target - dist) / v
            if left <= 0.07:                    # dernier bout : sans relire l'écran
                self.wait(left)
                return
            self.wait(0.05)
            v2 = self.current_speed(haste_cap)
            t2 = self.clock
            dist += (v + v2) / 2 * (t2 - t)
            v, t = v2, t2

    def speed_correction(self):
        if not self.cfg.get("speed_correction", True) or not self.vision.available():
            return False
        # capture trop lente (capture d'écran classique) : la correction ferait plus de mal que de bien
        return getattr(self.vision, "last_grab_s", 0) < 0.12

    def current_speed(self, haste_cap=0):
        base = max(float(self.cfg["move_speed"]), 1.0)
        try:
            f = self.frame()
        except Exception:  # noqa: BLE001
            f = None
        if f is None:
            return base
        top = self.vision.oy(f) + movespeed.AREA_TOP
        area = f[top:top + movespeed.AREA_H]
        if area.shape[0] < movespeed.AREA_H:
            return base
        b = movespeed.buffs(area)
        if not b[0]:
            # fin de Haste : le fond gris clair de l'icône s'est vidé et la lecture de Natro ne la
            # voit plus ; on cherche le dessin du bonhomme (≈ 5 ms, relu au plus 4 fois par seconde)
            last_t, last_v = getattr(self, "_haste_fb", (-1.0, (0, False)))
            if self.clock - last_t >= 0.25:
                try:
                    last_v = buffbar.haste(f, self.vision.oy(f))
                except Exception:  # noqa: BLE001
                    last_v = (0, False)
                self._haste_fb = (self.clock, last_v)
            if last_v[0]:
                b = (last_v[0], b[1] or last_v[1]) + tuple(b[2:])
        # Le cadre gris clair « E … » (boutique, distributeur) ressemble à l'icône de haste :
        # tant qu'il est affiché, on garde la haste lue juste avant.
        try:
            prompt = self.vision.e_prompt(f)
        except Exception:  # noqa: BLE001
            prompt = False
        prev = getattr(self, "_last_buffs", None)
        if prompt:
            b = ((prev[0], prev[1]) if prev else (0, False)) + tuple(b[2:])
        # L'icône est parfois cachée une image sur deux (chiffres de dégâts, effets) : la haste ne
        # disparaît pas d'un coup dans le jeu, on garde donc la dernière lecture 2 s, et pareil
        # pour l'ours (sinon la vitesse saute 49 → 29 → 49 à chaque seconde).
        now = self.clock
        seen = getattr(self, "_buff_seen", {})
        if b[0]:
            seen["haste"] = (now, b[0], b[1])
        elif "haste" in seen and now - seen["haste"][0] < 2.0:
            b = (seen["haste"][1], seen["haste"][2]) + tuple(b[2:])
        if b[3]:
            seen["bear"] = now
        elif "bear" in seen and now - seen["bear"] < 2.0:
            b = tuple(b[:3]) + (True,) + tuple(b[4:])
        self._buff_seen = seen
        self._last_buffs = b
        v = movespeed.speed(base, b, haste_cap)
        self._note_speed(b, v, area)
        return v

    def _note_speed(self, b, v, area):
        """Dit dans le journal quand les buffs de vitesse changent (au plus toutes les 5 s),
        et garde une image de la bande lue (settings/debug_buffs.png) pour vérifier."""
        what = movespeed.describe(b)
        base = float(self.cfg["move_speed"])
        self.speed_text = (f"Speed {v:.0f} · {what}" if what else f"Speed {base:g}")
        last, at = self._speed_note
        # le journal suit à quelques secondes près (la vitesse, elle, est relue toutes les 50 ms ;
        # sans délai les piles de haste qui montent rempliraient le journal)
        wait_s = 0 if self.cfg.get("detailed_log", True) else 5
        if what != last and (self.clock - at > wait_s or last is None):
            self._speed_note = (what, self.clock)
            if what:
                self.log(f"Speed buffs: {what} → walking at {v:.0f} instead of "
                         f"{float(self.cfg['move_speed']):g}.")
            elif last:
                self.log("Speed buffs gone: normal walking speed.")
        if (what or not self._buffs_saved) and not getattr(self, "_buffs_saved_hit", False):
            try:
                from PIL import Image
                import numpy as _np
                Image.fromarray(area.clip(0, 255).astype(_np.uint8)).save(
                    C.os.path.join(C.SETTINGS_DIR, "debug_buffs.png"))
                self._buffs_saved = True
                self._buffs_saved_hit = bool(what)
            except Exception:  # noqa: BLE001
                pass

    def nm_walk(self, tiles, *actions):
        codes = [self.key(a) for a in actions]
        if getattr(self, "_in_path", None):
            self.dlog(f"Walk {float(tiles):g} tiles {'+'.join(actions)}")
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
        if kind == "pattern" and natro.is_custom(name):
            from . import patterns
            ctx.only_keys = patterns.game_keys(self.cfg)
        t0 = self.clock
        if kind != "pattern":
            self.hive_confirmed = self._at_spawn = False
            self.dlog(f"Path {kind}-{name}: start (speed {float(self.cfg['move_speed']):g})")
        prev_path, self._in_path = getattr(self, "_in_path", None), (None if kind == "pattern" else name)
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
            self._in_path = prev_path
            for a in ("forward", "back", "left", "right", "jump", "interact", "shift"):
                c = self.key(a)
                if c in self.kb.held:
                    self.kb.up(c)
        if kind != "pattern":
            self.dlog(f"Path {kind}-{name}: done in {self.clock - t0:.1f} s")
        return True

    def play_path(self, name):
        """Trajet enregistré par l'utilisateur (remplace celui de Natro)."""
        data = C.load_path(name)
        if not data:
            return False
        self.hive_confirmed = self._at_spawn = False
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
            self.alert(f"↩️ Cannon not found (attempt {attempt + 1}): the macro reset your character.")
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
        scores, f = [], None
        for _ in range(8):
            f = self._frame_after_turn(f)
            scores.append(self.vision.honeycomb(f) if f is not None else 0.0)
            self.send_keys(f"{{{self.k('rot_right')}}}")
        # lissé avec les voisins : face au mur de ruches, le jaune est au plus fort ET entouré de
        # jaune (une ruche décorée, d'une autre couleur, ne fausse plus le résultat)
        smooth = [scores[i - 1] / 2 + scores[i] + scores[(i + 1) % 8] / 2 for i in range(8)]
        best = max(range(8), key=lambda i: smooth[i])
        self.dlog("Hive wall: " + " ".join(f"{s:.0%}" for s in scores))
        flat = max(scores) - min(scores) < 0.05
        if scores[best] < 0.06 or flat:
            self.log(f"Hive wall not clear enough (best {scores[best]:.0%}), trying Natro's method.")
            return False
        turn = (best + 4) % 8                    # après 8 crans on est revenu au départ
        if turn:
            self.send_keys(f"{{{self.k('rot_right')} {turn}}}")
        self.send_keys(f"{{{self.k('zoom_out')} 5}}", self.cfg["key_delay"])
        return True

    def _frame_after_turn(self, before):
        """Image une fois la caméra tournée : dès que la vue a changé puis ne bouge plus, sinon après
        le délai habituel (0,3 s). `before` : image d'avant la touche."""
        limit = 0.3 + self.cfg["key_delay"] / 1000
        if before is None:
            self.wait(limit)
            return self.frame()

        def gap(a, b):
            if a is None or b is None or a.shape != b.shape:
                return 0.0
            a, b = (x[::24, ::24, :3].astype("float32") for x in (a, b))
            return float(abs(a - b).mean())
        t0, last, changed = self.clock, before, False
        while True:
            self.wait(0.04)
            f = self.frame()
            if self.clock - t0 >= limit:
                return f
            changed = changed or gap(before, f) > 12
            if changed and gap(last, f) < 2.5 and self.clock - t0 >= 0.1:
                return f
            last = f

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
        self._at_spawn = False
        self.press_reset()

    def _close_reset_popup(self):
        """Ferme une fenêtre centrée avec un bouton de fermeture (tutoriel…) avant d'envoyer les
        touches du reset : elle les absorberait."""
        if not self.vision.available():
            return
        f = self.frame()
        pos = self.vision.blocking_close_button(f)
        if pos is None:
            return
        for _ in range(2):
            self.mouse_move(pos[0] - 3, pos[1])
            self.wait(0.1)
            if self.mouse_move(*pos):
                self.kb.click(0.15)
            self.wait(0.7)
            f = self.frame()
            if f is None:
                continue
            pos = self.vision.blocking_close_button(f)
            if pos is None:
                self.mouse_move(350, self.vision.oy(f) + 100)
                self.log("Closed a blocking game window before reset.")
                return
        raise RuntimeError("A blocking game window did not close; cannot reset safely.")

    def press_reset(self):
        """Échap, R, Entrée, puis attente du respawn. Sous Sober le menu s'ouvre avec une
        animation : on laisse plus de temps entre les touches, et si le menu est resté
        ouvert (touches perdues), on le ferme et on recommence."""
        self.reset_time = time.time()          # Natro : resetTime (nm_deathCheck ignore les 20 s suivantes)
        self.you_died = False
        kd = (250 + self.cfg["key_delay"]) / 1000
        for attempt in range(3):
            self._close_reset_popup()
            f = self.frame() if self.vision.available() else None
            was_home = f is None or self.vision.at_hive(f)
            self.tap("menu", 0.05)
            self.wait(kd + 0.35)
            self.tap("reset", 0.05)
            self.wait(kd + 0.25)
            self.tap("confirm", 0.05)
            self._wait_respawn(float(self.cfg["respawn_delay"]), was_home)
            f = self.frame() if self.vision.available() else None
            if f is None or not self.vision.esc_menu(f):
                return
            self.log("[!] The Roblox menu stayed open after the reset: closing it and trying again.")
            self.tap("menu", 0.05)
            self.wait(1)

    def _wait_respawn(self, limit, was_home):
        """Attend de réapparaître : au plus `limit` s, moins si le bouton de sa ruche (« Make Honey »…)
        se montre avant. S'il était déjà là avant le reset, il ne prouve rien : on attend tout."""
        t0, seen = self.clock, 0
        if not was_home:
            self.wait(min(1.5, limit))
            while self.clock - t0 < limit:
                f = self.frame()
                home = f is not None and not self.vision.esc_menu(f) and self.vision.at_hive(f)
                seen = seen + 1 if home else 0
                if seen >= 3:
                    self.wait(min(0.5, max(limit - (self.clock - t0), 0)))    # la caméra se pose
                    self.dlog(f"Back at the hive after {self.clock - t0:.1f} s")
                    return
                self.wait(0.1)
        self.wait(max(limit - (self.clock - t0), 0))

    def claim_prompt(self):
        """Bouton « Claim Hive » (E) visible en haut de l'écran ?"""
        f = self.frame()
        if f is None:
            return False
        W = f.shape[1]
        area = self.vision.sub(f, W // 2 - 200, self.vision.oy(f), 400, 125)
        return find(area, template("claimhive"), 2) is not None

    def has_hive(self):
        """Verify ownership at respawn; an unrecognized spawn is not proof of a hive."""
        self.raw_reset()
        f = self.frame()
        if f is None or self.vision.at_hive(f):
            self._at_spawn = f is not None              # le prochain reset n'a plus qu'à s'orienter
            return True
        return not self.detect_spawn()

    def _take(self, slot):
        self.tap("interact", 0.1)
        deadline = self.clock + 3
        while True:
            f = self.frame()
            if f is not None and self.vision.at_hive(f):
                break
            if self.clock >= deadline:
                self.log(f"Hive slot {slot}: no ownership prompt after claiming.")
                return False
            self.wait(0.2)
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
            if self.claim_prompt() and self._take(preferred):
                return True
            # 2) on longe les ruches 1 → 6 et on prend la première libre
            self.raw_reset()
            self.send_keys(f"{{{self.k('zoom_out')} 8}}")
            self.walk_slot_move(1)
            for slot in range(1, 7):
                if slot > 1:
                    self.nm_walk(9.2, "left")
                self.wait(0.5)
                if self.claim_prompt() and self._take(slot):
                    return True
            self.log(f"No free hive found (try {attempt + 1}).")
        self.log("[!] Couldn't claim a hive: claim one yourself, then press F1 again.")
        return False

    # =============================================================== reset
    def _guard_stray_window(self):
        """Entre deux passages : si un clic perdu a ouvert une fenêtre (tutoriel, infos d'une abeille),
        elle bloque la marche et le clic automatique continue dessus ; on la ferme. Sinon on remet la
        souris à sa place habituelle (350, offsetY+100, comme Natro) : le clic automatique clique là
        où elle est, et ne doit jamais rester sur le « ? »."""
        if not self.vision.available():
            return
        f = self.frame()
        if f is None:
            return
        oy = self.vision.oy(f)
        if vision_mod.bee_card_close(f, oy) is not None:
            self.close_bee_card()
        else:
            self.mouse_move(350, oy + 100)

    def close_bee_card(self):
        """Ferme ce qu'un clic perdu a pu ouvrir : question Yes / No, infos d'une abeille, tutoriel,
        inventaire ou stickers."""
        if not self.vision.available():
            return False
        machines.close_question(self)
        closed = False
        for _ in range(3):
            f = self.frame()
            if f is None:
                return closed
            oy = self.vision.oy(f)
            pos = vision_mod.bee_card_close(f, oy)
            if pos is None:
                break
            self.click_at(*pos)
            self.wait(0.3)
            self.mouse_move(350, oy + 100)
            self.wait(0.3)
            if vision_mod.bee_card_close(self.frame(), oy) is None:
                self.log("Closed a window opened by a stray click.")
                closed = True
                break
        else:
            self.debug_shot("bee_card")
        from . import feed
        if feed.menu_open(self, "itemmenu"):
            feed.close_menu(self, "itemmenu")
            closed = True
        return closed

    def reset_character(self, convert=True, force=False):
        """nm_Reset : Échap + R + Entrée, attente, orientation de la caméra (+ conversion).
        Comme Natro : rien à faire si on est déjà devant sa ruche (hive_confirmed)."""
        self.set_shift_lock(False)
        self.kb.release_all()
        self.close_bee_card()
        if self.hive_confirmed and not force:
            self._close_reset_popup()
            self.dlog("Already at the hive: no reset needed.")
            if convert:
                self.convert()
            return
        self.spend("resets")
        for attempt in range(3):
            fresh, self._at_spawn = self._at_spawn and not force, False
            if not fresh:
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
            mode = self.cfg.get("spawn_mode", "auto")
            f = self.frame()
            # nm_Reset (Natro) : si !atHive() && nm_DetectSpawn() -> ZoomOut 8 +
            # spawnMoveTo(slot), puis confirmation atHive() ; sinon
            # nm_SetHiveCameraDirection(4). Adaptation Sober : le bitmap colhey
            # d'origine (capture Windows, fond animé inclus) ne matchait jamais
            # sous Sober ; recapturé depuis une frame Sober (texte seul), et la
            # confirmation utilise at_hive() (colhey OU makehoney/collectpollen,
            # qui matchent aussi sous Sober) — flux de Natro inchangé.
            # Les modes "spawn"/"hive" sont des ajouts Natrux (sans vision complète).
            if mode == "spawn":
                self.send_keys(f"{{{self.k('zoom_out')} 8}}")
                self.walk_slot_move()
                self.wait(0.5)
                f = self.frame()
                if f is not None and self.vision.at_hive(f):
                    break
            elif mode == "hive":
                if self.set_hive_camera_direction(4):
                    break
            elif f is not None and not self.vision.at_hive(f) and self.detect_spawn():
                self.send_keys(f"{{{self.k('zoom_out')} 8}}")
                self.walk_slot_move()
                self.wait(0.5)
                f = self.frame()
                if f is not None and self.vision.at_hive(f):
                    break
            elif self.set_hive_camera_direction(4):
                break
            self.log("Hive not detected after the reset, trying again.")
            self.debug_shot("hive")
        self.hive_confirmed = True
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
    def _read_buff_bar(self, ff):
        """Barre des buffs → StatMonitor (core/buffbar.py). Garde l'image lue de temps en temps
        (settings/debug_buffbar.png) avec ce qui a été reconnu, pour vérifier."""
        try:
            oy = self.vision.oy(ff)
            found = buffbar.icons(ff, oy)
            sv = buffbar.to_stats(found)
            # Haste et ours : la détection de vitesse de Natrux (faite pour Sober) complète
            if self.stats.buffs and time.time() - self.stats.buffs[-1][0] < 15:
                mb = self.stats.buffs[-1]
                sv["haste"] = max(sv.get("haste", 0), mb[1])
                sv["bear"] = max(sv.get("bear", 0), mb[4])
            self.stats.sbuffs.append((time.time(), sv))
            self.stats.sbuffs = [x for x in self.stats.sbuffs if x[0] > time.time() - 13 * 3600]
            seen = ", ".join(f"{ic['kind']}{'' if ic['value'] in (None, 1) else ' x' + str(ic['value'])}"
                             for ic in found)
            if seen != getattr(self, "_buffbar_seen", None):
                self._buffbar_seen = seen
                self.dlog("Buffs: " + (seen or "none recognised"))
                if time.time() - getattr(self, "_buffbar_saved", 0) > 60:
                    self._buffbar_saved = time.time()
                    buffbar.save_debug(ff, oy, found, C.os.path.join(C.SETTINGS_DIR, "debug_buffbar.png"))
        except Exception as exc:  # noqa: BLE001
            if not getattr(self, "_buffbar_err", False):
                self._buffbar_err = True
                self.dlog(f"Buff bar: {type(exc).__name__}: {exc}")
        finally:
            self._smon_busy = False

    def _bag_monitor(self):
        while not self._stop_ev.is_set():
            interval = max(float(self.cfg.get("bag_check_interval_s", 1)), 0.3)
            if self._run_ev.is_set():
                pct, f = None, None
                method = self.cfg.get("bag_method", "natro")
                if method != "off":
                    f = self.vision.frame()
                    if f is not None:
                        if method == "natro":
                            pct = self.vision.bag_natro(f)
                        elif self.meter.ready():
                            from PIL import Image
                            pct = self.meter.percent(Image.fromarray(f.astype("uint8")))
                self._death_check(f, pct)
                if pct is not None:
                    last = getattr(self, "_bag_logged", None)
                    if last is None or abs(pct - last) >= 10:
                        self._bag_logged = pct
                        self.dlog(f"Bag {pct} %")
                    self.bag = (pct, time.time())
                # nuit (comme background.ahk de Natro)
                if time.time() - getattr(self, "_night_t", 0) >= 3 and self.night.wanted():
                    self._night_t = time.time()
                    try:
                        self.night.check(f if f is not None else self.vision.frame())
                    except Exception:  # noqa: BLE001
                        pass
                # buffs pour le StatMonitor, toutes les 6 s, à côté (la lecture prend ~0,3 s)
                if (time.time() - getattr(self, "_smon_t", 0) >= 6
                        and not getattr(self, "_smon_busy", False)):
                    self._smon_t = time.time()
                    ff = f if f is not None else self.vision.frame()
                    if ff is not None:
                        self._smon_busy = True
                        threading.Thread(target=self._read_buff_bar, args=(ff,), daemon=True).start()
                # sac et buffs toutes les 10 s, pour le rapport horaire
                if time.time() - getattr(self, "_stat_t", 0) >= 10:
                    self._stat_t = time.time()
                    self.stats.add_bag(pct)
                    if f is None:
                        f = self.vision.frame()
                    if f is not None:
                        try:
                            top = self.vision.oy(f) + movespeed.AREA_TOP
                            area = f[top:top + movespeed.AREA_H]
                            if area.shape[0] == movespeed.AREA_H:
                                self.stats.add_buffs(movespeed.buffs(area))
                        except Exception:  # noqa: BLE001
                            pass
                # compteur de miel : une lecture par minute (courbe du miel par heure)
                if f is not None and time.time() - getattr(self, "_honey_t", 0) >= 60:
                    self._honey_t = time.time()
                    try:
                        from PIL import Image
                        self.stats.add_honey(report.read_honey(Image.fromarray(f.clip(0, 255).astype("uint8"))))
                    except Exception:  # noqa: BLE001
                        pass
            # rapport horaire, à l'heure pile (comme Natro), si la session a au moins 10 min
            hour = time.localtime().tm_hour
            if getattr(self, "_report_hour", None) is None:
                self._report_hour = hour
            elif hour != self._report_hour:
                self._report_hour = hour
                key = time.strftime("%Y-%m-%d %H")
                if (self.cfg.get("webhook_hourly", True) and time.time() - self.stats.start > 600
                        and Engine.last_hourly != key):
                    Engine.last_hourly = key             # un seul par heure, même après une reconnexion
                    threading.Thread(target=self.send_hourly_report, daemon=True).start()
            self._stop_ev.wait(interval)

    def _death_check(self, f, pct):
        """nm_deathCheck de Natro (submacros/background.ahk) : « died! » dans la moitié basse droite de
        l'écran, plus de 20 s après le dernier reset, au plus une détection toutes les 10 s. Natro le
        fait une fois par tour de sa boucle d'arrière-plan (sleep 1000) : ici, une fois par tour de
        _bag_monitor (bag_check_interval_s = 1 s par défaut). Rien d'autre ne compte comme une mort :
        en fin de partie plusieurs objets vident le sac sans mort (conversion instantanée…).

        Diagnostic seulement (aucune décision) : si le sac tombe à ~0 % pendant une récolte sans que le
        message ait été vu, on garde les dernières images (settings/debug_bagempty_*.png) pour voir si
        le message était à l'écran (modèle à refaire) ou si ce n'était pas une mort."""
        now = time.time()
        if f is not None and now - self.reset_time > 20 and now - self._last_death > 10:
            H, W = f.shape[:2]
            try:
                if find(self.vision.sub(f, W // 2, H // 2, W - W // 2, H - H // 2),
                        template("natro/files/died"), 50) is not None:
                    self._last_death = now
                    self.you_died = True
                    self.log("You died (\"died!\" message seen).")
            except Exception:  # noqa: BLE001
                pass
        if f is not None:
            self._recent_frames.append(f)
        prev, self._bag_prev = self._bag_prev, pct
        if (self._gathering and pct is not None and prev is not None and prev >= 15 and pct <= 3
                and now - self.reset_time > 20 and now - self._bag_empty_at > 30 and not self.you_died):
            self._bag_empty_at = now
            self.log(f"Bag emptied while gathering ({prev} % → {pct} %), no death banner seen: not treated "
                     "as a death (frames: settings/debug_bagempty_*.png).")
            try:
                from PIL import Image
                for i, fr in enumerate(self._recent_frames):
                    Image.fromarray(fr.clip(0, 255).astype("uint8")).save(
                        C.os.path.join(C.SETTINGS_DIR, f"debug_bagempty_{i}.png"))
            except Exception:  # noqa: BLE001
                pass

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
        if not natro.has_script("pattern", slot["pattern"]):     # pattern importé supprimé ou abîmé
            self.log(f"[!] Pattern “{slot['pattern']}” is missing or unreadable: using Snake instead.")
            slot = {**slot, "pattern": "Snake"}
        self.afb.plan(field)                        # Auto Field Boost (comme Natro)
        if self.afb.use_booster:
            self.afb.booster(field)
        self.reset_character(convert=True)
        self.set_phase(f"Going to {field}")
        self.wh_status(f"Traveling: {field}")
        if not self.goto_field(field):
            return
        self.just_converted = False
        self.close_bee_card()
        self.set_phase(f"Gathering: {field}")
        self.wh_status(f"Gathering: {field}\nLimit {slot.get('gather_minutes', '?')} min · {slot['pattern']} "
                       f"{slot['size']} ×{slot['width']} · Return: {slot.get('return_type', 'Walk')}",
                       webhook.GREEN)
        self._gather_t0 = self.clock
        self.log(f"Gathering at {field} — {slot['pattern']} {slot['size']} x{slot['width']}, "
                 f"sprinkler {slot['sprinkler_loc']} {slot['sprinkler_dist']}.")
        self.record_start("gather_start", 25)      # pose de l'arroseur, caméra, début du motif
        self.set_sprinkler(field, slot["sprinkler_loc"], int(slot["sprinkler_dist"]))
        rot_dir, rot_n = slot.get("rotate_dir", "None"), int(slot.get("rotate_times", 1))
        if rot_dir != "None":
            self.send_keys(f"{{{self.k('rot_left' if rot_dir == 'Left' else 'rot_right')} {rot_n}}}")
        self.remember_sprinklers()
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

        afb_t = [0.0]
        quest_t = [self.clock]
        watch = bool(slot.get("quest_watch"))
        if watch:
            self.quests.watch_start(slot)           # journal des quêtes laissé ouvert

        def check():
            self.hotbar_tick()
            if self.clock - afb_t[0] >= 1:
                afb_t[0] = self.clock
                self.afb.tick(field)
            if self.clock - start >= limit:
                return "Time's up"
            if watch and self.clock - quest_t[0] >= 3:
                quest_t[0] = self.clock
                if self.quests.watch_done(slot):
                    return "Quest objective complete"
            if self.you_died:                     # Natro : youDied -> « You Died! »
                return "You Died!"
            if self.night.pending:                # nm_NightInterrupt de Natro : la nuit passe avant la récolte
                return "Night started"
            if self.bosses.mondo_due():
                return "Mondo Chick is out"
            pct = self.bag_percent()
            if pct is not None and pct >= pack - 2:
                return f"Bag at {pct} %"
            return None

        def urgent_check():
            """Pattern « ;@NoInterrupt » : Natro le laisse finir sauf pour la mort, la nuit et la
            déconnexion (bypass), qui l'interrompent tout de suite."""
            if self.you_died:
                return "You Died!"
            if self.night.pending:
                return "Night started"
            return None

        reason = "Time's up"
        self._gathering = True
        self._bag_prev = None
        no_interrupt = False
        try:
            with open(natro.pattern_path(slot["pattern"]), encoding="utf-8-sig", errors="replace") as fh:
                fn_src = fh.read()
            no_interrupt = ";@NoInterrupt" in fn_src
        except OSError:
            pass
        tool = self.cfg.get("tool_mode", "Click")
        drift = (slot.get("drift_comp") and self.vision.available()
                 and self.cfg.get("sprinkler_type") == "Supreme" and slot["pattern"] != "Stationary")
        if slot.get("drift_comp") and self.cfg.get("sprinkler_type") != "Supreme":
            self.warn_once("drift", "Drift compensation needs the Supreme Saturator (Hive → Sprinkler).")
        recenter = (self.vision.available() and self.cfg.get("sprinkler_type") == "Supreme")
        passes = 0
        false_full = 0

        def really_full(r):
            """Sac « plein » : la capacité du sac peut être plus grande dans le champ (objets,
            boosts de champ). Sorti du champ, le pollen dépasse la capacité normale et le sac
            paraît plein alors qu'il ne l'est pas. On revient d'abord sur l'arroseur et on relit."""
            nonlocal false_full
            if not (r and r.startswith("Bag") and recenter) or false_full >= 5:
                return True
            self.drift_compensation(0.35)
            t = time.time() + 0.3                  # une lecture du sac faite après le retour
            for _ in range(30):
                self.wait(0.1)
                if self.bag and self.bag[1] > t:
                    break
            pct = self.bag[0] if self.bag and self.bag[1] > t else None
            if pct is not None and pct < pack - 2:
                false_full += 1
                self.log(f"Bag looked full outside the field: back on the sprinkler, bag at {pct} %, "
                         "gathering on.")
                return False
            return True

        while True:
            try:
                while self.clock - start < limit:
                    if tool == "Hold":
                        self.kb.down(BTN_LEFT)
                    elif tool == "Click":
                        self.start_autoclick()
                    self.gather_check = urgent_check if no_interrupt else check
                    try:
                        passes += 1
                        self.run_script("pattern", slot["pattern"], extra)
                        bag = self.bag_percent()
                        self.dlog(f"Pattern pass {passes} done — bag "
                                  f"{'?' if bag is None else f'{bag} %'}, {self.clock - start:.0f} s in the field")
                        if drift:
                            self.drift_compensation()
                    finally:
                        self.gather_check = None
                        self.stop_autoclick()
                        self.kb.up(BTN_LEFT)
                    self._guard_stray_window()             # tutoriel ouvert par un clic perdu, souris au repos
                    # entre deux passages (souris libre) : on regarde la quête, quitte à faire
                    # défiler le journal s'il a bougé
                    if watch and self.quests.watch_done(slot, scroll=True):
                        reason = "Quest objective complete"
                        break
                    r = check()
                    if r:
                        reason = r
                        break
            except GatherInterrupt as gi:
                reason = str(gi)
            except (StopMacro, CannonFailed):
                raise
            except Exception as exc:  # noqa: BLE001
                if not natro.is_custom(slot["pattern"]):
                    raise
                # un pattern importé qui plante ne doit pas arrêter la macro
                self.log(f"[!] Pattern “{slot['pattern']}” failed ({exc}): using Snake instead.")
                slot = {**slot, "pattern": "Snake"}
                extra["FieldPattern"], no_interrupt = "Snake", False
                self.kb.release_all()
                continue
            finally:
                self.stop_autoclick()
                self.kb.up(BTN_LEFT)
                self.gather_check = None
            self.kb.release_all()
            if self.clock - start < limit and not really_full(reason):
                reason = "Time's up"
                continue
            break
        self.kb.release_all()
        if watch:
            self.quests.watch_stop()
        self._gathering = False
        self.log(f"Gathering finished ({reason}).")
        spent = self.clock - getattr(self, "_gather_t0", self.clock)
        self.stats.field_time[field] = self.stats.field_time.get(field, 0) + spent
        if slot.get("quest_keys"):
            self.quests.note_time(slot, spent, reason == "Quest objective complete")
        self.wh_status(f"Gathering: Ended\nTime {int(spent) // 60:02d}:{int(spent) % 60:02d} · {reason} · "
                       f"Return: {slot.get('return_type', 'Walk')}", webhook.GREEN)
        self.record_start("walkback", 120)         # fin du motif + retour à la ruche
        self.set_shift_lock(False)
        # nm_gather de Natro : bypass si le gather est interrompu par la nuit, une déconnexion,
        # une mort ou un miel inactif. Pas de retour à pied (le personnage est au milieu du
        # motif, le trajet partirait d'un mauvais endroit) : on reset.
        bypass = any(k in str(reason).lower() for k in ("night", "disconnect", "died", "inactive honey"))
        if bypass:
            self.log(f"Gather interrupted ({reason}): skipping the walk back, resetting (like Natro).")
        elif rot_dir != "None":
            self.send_keys(f"{{{self.k('rot_right' if rot_dir == 'Left' else 'rot_left')} {rot_n}}}")
        self.convert_gather_flag = True
        if not bypass and slot.get("return_type", "Walk") == "Walk":
            # le trajet de retour de Natro part du champ : si le motif nous a fait dériver
            # (ou sortir du champ), on revient d'abord sur l'arroseur
            if self.cfg.get("sprinkler_type") == "Supreme" and self.vision.available():
                self.set_phase("Back to the sprinkler")
                self.drift_compensation(0.35, tries=20)
            self.set_phase("Returning to hive")
            self.wh_status("Traveling: Hive")
            if self.run_script("wf", natro.path_id(field)):
                extras.wreath(self)                 # Beesmas : Honey Wreath, près des ruches
                found = self.find_hive_slot()
                path = self.record_stop()          # le dernier retour est toujours gardé
                if not found and path:
                    self.log("(the walk back is recorded: settings/debug_walkback.gif)")
                return
        self.record_stop(keep=False)
        self.reset_character(convert=True)

    def remember_sprinklers(self):
        """Juste après la pose : on est sur NOTRE arroseur. Les autres Supreme Saturators visibles
        sont à d'autres joueurs ; on retient où ils sont par rapport au nôtre (parts d'écran)."""
        self._other_sprinklers = []
        if self.cfg.get("sprinkler_type") != "Supreme" or not self.vision.available():
            return
        for _ in range(6):                           # leur halo change de couleur : plusieurs images
            self.wait(0.1)
            f = self.frame()
            if f is None:
                return
            H, W = f.shape[:2]
            for x, y, top in self.vision.sprinklers(f, 0.45):
                dx, dy = x / W - 0.5, y / H - 0.5
                if (top and math.hypot(dx, dy) > 0.12
                        and all(math.hypot(dx - ox, dy - oy) > 0.05 for ox, oy in self._other_sprinklers)):
                    self._other_sprinklers.append((dx, dy))
        if self._other_sprinklers:
            self.dlog(f"{len(self._other_sprinklers)} other Supreme Saturator(s) around: ignoring them")

    def our_sprinkler(self, f, reach, near=None):
        """Notre Supreme Saturator dans l'image, en parts d'écran depuis le centre (dx, dy), ou
        None. `near` : où il était à l'image d'avant (on suit le même au lieu de sauter sur un autre)."""
        H, W = f.shape[:2]
        cands = [(x / W - 0.5, y / H - 0.5, top)
                 for x, y, top in self.vision.sprinklers(f, min(reach + 0.1, 0.45))]
        if near is not None:
            cands = [c for c in cands if math.hypot(c[0] - near[0], c[1] - near[1]) < 0.15]
            cands.sort(key=lambda c: math.hypot(c[0] - near[0], c[1] - near[1]) + (0 if c[2] else 0.05))
            return cands[0][:2] if cands else None
        others = getattr(self, "_other_sprinklers", [])
        best = None
        for dx, dy, top in cands:
            d = math.hypot(dx, dy)
            if d > reach or (not top and d > 0.12):  # trop loin, ou loin sans pot jaune : pas sûr
                continue
            # si c'était celui d'un autre joueur, le nôtre serait à (dx - ox, dy - oy) : on garde
            # l'explication qui demande la plus petite dérive
            if any(math.hypot(dx - ox, dy - oy) < d for ox, oy in others):
                continue
            # si c'est le nôtre, les autres doivent être à leur place autour de lui
            seen = sum(any(math.hypot(dx + ox - cx, dy + oy - cy) < 0.08 for cx, cy, _ in cands)
                       for ox, oy in others)
            score = d - 0.15 * seen
            if best is None or score < best[0]:
                best = (score, (dx, dy))
        return best[1] if best else None

    def drift_compensation(self, reach=0.25, tries=8):
        """nm_fieldDriftCompensation de Natro : si notre Supreme Saturator n'est plus au milieu de
        l'écran, on marche vers lui jusqu'à ce qu'il y revienne. Le joueur reste ainsi au centre de
        son champ au lieu de dériver au fil des passages du motif. Pour ne jamais sortir du champ :
        rien au-delà de `reach` (part de l'écran), distance de marche limitée, arrêt si on
        s'éloigne."""
        pos = None
        for _ in range(tries):                       # halo bleu ↔ cyan : pas visible à chaque image
            f = self.frame()
            if f is None:
                return
            pos = self.our_sprinkler(f, reach)
            if pos is not None:
                break
            self.wait(0.08)
        if pos is None:
            self.dlog("Drift: our sprinkler not seen near the middle of the screen, can't recenter")
            if not getattr(self, "_drift_shot", False):      # une image par session pour comprendre
                self._drift_shot = True
                self.debug_shot("drift")
            return
        for n in range(2):                           # 2e tour : petite correction si on l'a dépassé
            pos = self._walk_to_sprinkler(pos, reach, first=n == 0)
            if pos is None:
                return

    # zone « au milieu » de Natro : de 1/2,14 à 1/1,88 de l'écran
    DRIFT_LO, DRIFT_HI = 1 / 2.14 - 0.5, 1 / 1.88 - 0.5

    def _walk_to_sprinkler(self, pos, reach, first=True):
        """Un trajet vers l'arroseur vu en `pos`. Renvoie sa position s'il faut encore corriger."""
        lo, hi = self.DRIFT_LO, self.DRIFT_HI
        x, y = pos
        held = {}
        if x < lo:
            held["h"] = "left"
        elif x > hi:
            held["h"] = "right"
        if y < lo:
            held["v"] = "forward"
        elif y > hi:
            held["v"] = "back"
        if not held:
            if first:
                self.dlog("Drift: centred on the sprinkler")
            return None
        self.dlog(f"Drift: sprinkler at {50 + x * 100:.0f} %, {50 + y * 100:.0f} % of the screen → "
                  f"walking {'+'.join(held.values())}")
        # au plus ~1/4 d'écran ≈ 20 à 25 studs : au-delà on ne suit plus le bon arroseur
        limit = min((5 + 120 * reach) / max(self.current_speed(), 1.0), 6)
        best, best_t = math.hypot(x, y), self.clock
        why = None
        for a in held.values():
            self.kb.down(self.key(a))
        t0 = self.clock
        try:
            while held:
                if held.get("h") == "left" and x >= lo or held.get("h") == "right" and x <= hi:
                    self.kb.up(self.key(held.pop("h")))
                if held.get("v") == "forward" and y >= lo or held.get("v") == "back" and y <= hi:
                    self.kb.up(self.key(held.pop("v")))
                if not held:
                    break
                if self.clock - t0 >= limit:
                    why = "walked far enough"
                    break
                self.wait(0.01)
                f = self.frame()
                pos = self.our_sprinkler(f, reach, (x, y)) if f is not None else None
                if pos is None:                      # perdu de vue : on s'arrête et on attend un peu
                    for a in held.values():
                        self.kb.up(self.key(a))
                    t_lost = self.clock
                    while pos is None and self.clock - t_lost < 0.8:
                        self.wait(0.02)
                        f = self.frame()
                        pos = self.our_sprinkler(f, reach, (x, y)) if f is not None else None
                    if pos is None:
                        self.dlog("Drift: lost the sprinkler while walking to it")
                        return None
                    paused = self.clock - t_lost
                    t0, best_t = t0 + paused, best_t + paused
                    for a in held.values():
                        self.kb.down(self.key(a))
                x, y = pos
                d = math.hypot(x, y)
                if d < best - 0.01:
                    best, best_t = d, self.clock
                elif d > best + 0.08 or self.clock - best_t > 0.7:
                    why = "not getting any closer"
                    break
        finally:
            for a in ("left", "right", "forward", "back"):
                self.kb.up(self.key(a))
        if why:
            self.dlog(f"Drift: stopped after {self.clock - t0:.1f} s ({why})")
            return None
        self.dlog(f"Drift: back on the sprinkler after {self.clock - t0:.1f} s")
        self.wait(0.1)
        f = self.frame()
        return self.our_sprinkler(f, reach, (x, y)) if f is not None else None

    def _sweep_for_hive(self):
        """Longe les ruches jusqu'au bouton de la sienne. Natro ne cherche que vers la gauche : arrivé
        un peu trop à gauche, on s'éloignait de sa ruche. Les trajets de Natro finissent devant la
        ruche 3 si c'est la nôtre (un peu à droite d'abord, alors), sinon à droite de toutes."""
        slot = int(self.cfg.get("hive_slot", 1))
        far = 9.2 * slot + 12                       # tuiles ; 9,2 d'une ruche à l'autre
        legs = ([("right", 8), ("left", 26), ("right", 40), ("left", 30)] if slot == 3
                else [("left", far), ("right", far + 10), ("left", 12)])
        passed = False
        for way, tiles in legs:
            skip = 4 if passed else 0               # studs : au demi-tour, l'image est encore en retard
            if passed:
                tiles = 14                          # on vient de la dépasser : elle est juste à gauche
            # vers la droite on la dépasse, pour toujours s'y arrêter en venant de la droite : les
            # trajets suivants partent ainsi du même endroit qu'avec Natro
            passed, dist = False, 0.0
            v, t = self.current_speed(), self.clock
            first = self.frame()
            self.kb.down(self.key(way))
            try:
                while dist < 4 * tiles:
                    f = self.frame()
                    if f is not None and dist >= skip and self.vision.confirm_at_hive(f):
                        if way == "left":
                            return True
                        passed = True
                    elif passed:
                        break
                    self.wait(0.01)
                    if self.clock - t >= 0.05:
                        v2, t2 = self.current_speed(), self.clock
                        dist += (v + v2) / 2 * (t2 - t)
                        v, t = v2, t2
            finally:
                self.kb.up(self.key(way))
            # mouvement réellement vu à l'écran : ~0 = bloqué contre un décor (la distance ci-dessus
            # est calculée au temps et à la vitesse, pas mesurée)
            moved = self._view_change(first, self.frame())
            self.dlog(f"Hive {slot}: {'just passed it' if passed else 'not seen'} going {way} "
                      f"({dist / 4:.0f} tiles timed, view moved {moved:.0f})")
        return False

    @staticmethod
    def _view_change(a, b):
        """Écart moyen (0-255) entre deux images réduites ; 0 si l'une manque."""
        if a is None or b is None or a.shape != b.shape:
            return 0.0
        return float(abs(a[::24, ::24, :3].astype("float32") - b[::24, ::24, :3].astype("float32")).mean())

    def find_hive_slot(self):
        """nm_findHiveSlot : longe les ruches jusqu'à voir « Make Honey », puis convertit."""
        if not self.vision.available():
            slot = int(self.cfg["hive_slot"])
            if slot != 3:
                self.nm_walk(9.2 * slot - 4, "left")
            self.convert(blind=True)
            return True
        # Une fenêtre ouverte par un clic perdu (tutoriel, infos d'abeille) bloque toute marche :
        # le balayage ne verrait jamais la ruche. On la ferme d'abord (rien à faire sinon).
        self.close_bee_card()
        confirmed = False
        f = self.frame()
        if f is not None and self.vision.confirm_at_hive(f):
            confirmed = True
        else:
            try:
                self._arrival = self.screen.grab()     # où le trajet de retour nous a laissés
            except Exception:  # noqa: BLE001
                self._arrival = None
            confirmed = self._sweep_for_hive()
        if confirmed:
            for i in range(1, 11):
                if i == 10:
                    confirmed = False
                    break
                self.wait(0.5)
                f = self.frame()
                if f is not None and self.vision.confirm_at_hive(f):
                    self.hive_confirmed = True      # nm_findHiveSlot : HiveConfirmed := 1
                    self.convert()
                    return True
                if i <= 5:
                    self.nm_walk(1.5, "right")      # dépassée en arrivant de la droite
                else:
                    self.nm_walk(3, "left")         # toujours rien : de l'autre côté, alors
        self.log("Hive not found while walking: resetting.")
        self.alert("↩️ Walk back missed the hive: the macro reset your character.")
        img = getattr(self, "_arrival", None)
        if img is not None:
            try:
                import os
                img.save(os.path.join(C.SETTINGS_DIR, "debug_walkback.png"))
                self.log("(saved where the walk back ended: settings/debug_walkback.png)")
            except Exception:  # noqa: BLE001
                pass
        self.reset_character(convert=True, force=True)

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
        self.stats.converts += 1
        self.wh_status("Converting: Bag", webhook.HONEY, screen=True)
        start = self.clock
        balloon_done = False
        bag_known = self.bag_enabled()
        pct = self.bag_percent()
        if not use_vision and not bag_known:
            self.wait(float(self.cfg.get("convert_blind_s", 60)))
        elif not bag_known or pct is None or pct > 0:
            zero, gone, tapped = None, 0, self.clock
            while self.clock - start < float(self.cfg["convert_max_s"]):
                self.wait(0.25)
                pct = self.bag_percent()
                if pct is not None:
                    self.status(f"Converting — bag {pct} %")
                if use_vision:
                    f = self.frame()
                    if f is not None:
                        # une seconde entre deux E : le premier arrêterait la conversion
                        if self.clock - tapped >= 1 and self.vision.make_honey(f):
                            self.tap("interact", 0.1)
                            tapped = self.clock
                        gone = 0 if self.vision.e_prompt(f) else gone + 1
                        if gone >= 2 and self.clock - start >= 1:    # il change de texte au début
                            break
                        if self.vision.balloon(f):
                            balloon_done = True
                            break
                if bag_known:
                    zero = None if pct != 0 else self.clock if zero is None else zero
                    if zero is not None and self.clock - zero >= 1:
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
                self.wh_status("Converting: Balloon", webhook.HONEY, screen=True)
                b0 = tapped = self.clock
                gone = 0
                while self.clock - b0 < 600:
                    self.wait(0.25)
                    f = self.frame()
                    if f is None:
                        continue
                    if self.clock - tapped >= 1 and self.vision.make_honey(f):
                        self.tap("interact", 0.1)
                        tapped = self.clock
                    gone = 0 if self.vision.e_prompt(f) else gone + 1
                    if gone >= 2 and self.clock - b0 >= 1 or self.vision.balloon(f):
                        break
            self.last_balloon = time.time()
            self.log("Balloon converted.")
            self.wh_status("Current Honey/Pollen", webhook.HONEY, honey_bar=True)
        elif want:
            self.warn_once("balloon", "Skipping the balloon (needs screen detection).")
        if not (want and use_vision):
            self.wh_status("Current Honey/Pollen", webhook.HONEY, honey_bar=True)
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

    def collect_list(self):
        """Dans l'ordre de nm_Collect de Natro : machines et distributeurs, Beesmas, puis le reste."""
        out = [(cid, name, cd, cid == "royaljellydis") for cid, name, cd in natro.COLLECTS]
        if extras.beesmas_active(self.cfg):
            out += [b for b in extras.BEESMAS if b[0] != "wreath"]
        return out + extras.OTHER

    def do_collects(self):
        for cid, name, cooldown, cannon in self.collect_list():
            if cid in ("antpass", "robopass"):
                continue                            # machines.ant / machines.robo, après le Blender
            if cid != "clock" and not getattr(self, "_machines_done", False):
                self._machines_done = True          # nm_Collect : Clock, Blender, Ant, Robo Pass…
                machines.blender(self)
                machines.ant(self)
                machines.robo(self)
            st = self.cfg["collects"].get(cid, {})
            if not st.get("enabled") or time.time() - st.get("last", 0) <= cooldown:
                continue
            if cannon and self.natro_vars()["MoveMethod"].lower() == "walk":
                self.warn_once("cannon_" + cid, f"{name} needs the “Cannon” move method.")
                continue
            collected, left = False, None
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
                    self.stats.collects += 1
                    collected = True
                    self.wait(extras.WAIT_AFTER_E.get(cid, 0))
                    if cid == "snowmachine":
                        # comme Natro : on enchaîne sur le Honeystorm, puis on ramasse
                        st["last"] = time.time()
                        self.save_cfg()
                        extras.snow_machine_to_honeystorm(self)
                        hs = self.cfg["collects"].setdefault("honeystorm", {"enabled": False, "last": 0})
                        if hs.get("enabled") and self.press_e_if_prompt():
                            hs["last"] = time.time()
                            self.log("Collected: Honeystorm.")
                        extras.loot_honeystorm(self)
                    elif cid == "honeystorm":
                        extras.loot_honeystorm(self)
                    elif cid in extras.LOOT:
                        self.set_phase(f"Looting: {name}")
                        extras.LOOT[cid](self)
                    break
                # pas de bouton E : pas encore prêt ? on lit le temps restant affiché par le jeu
                left = self.read_cooldown_left()
                if left:
                    break
            now = time.time()
            if collected:
                st["last"] = now
            elif left:
                # minuteur : on revient pile quand le jeu dit que ce sera prêt (+30 s de marge)
                st["last"] = now + left + 30 - cooldown
                self.log(f"{name} not ready yet: back in {report.duration(left + 30)} (timer set).")
            else:
                st["last"] = now + 15 * 60 - cooldown
                self.log(f"{name}: not collected and no time left shown; trying again in 15 min.")
                self.debug_shot(f"collect_{cid}")
            self.cfg["collects"][cid] = st
            self.save_cfg()
        self._machines_done = False
        games = (["Winter"] if extras.beesmas_active(self.cfg) else []) + ["Normal", "Mega", "Extreme"]
        for game in games:                          # nm_MemoryMatch, dans l'ordre de Natro
            if memorymatch.due(self, game):
                memorymatch.play(self, game)
        machines.sticker_printer(self)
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

    def read_cooldown_left(self):
        """Temps restant affiché près d'un objet pas encore prêt (panneau au-dessus, message),
        lu à l'écran (OCR). None si rien de lisible."""
        if not (self.vision.available() and report.ocr_available()):
            return None
        try:
            img = self.screen.grab()
            if img is None:
                return None
            reg = self.vision.region()
            if reg:
                img = img.crop(tuple(reg))
            W, H = img.size
            txt = report.ocr_text(img.crop((int(W * 0.15), int(H * 0.08), int(W * 0.85), int(H * 0.8))))
        except Exception:  # noqa: BLE001
            return None
        left = report.parse_duration(txt)
        self.dlog(f"Cooldown text read: {' '.join(txt.split())[:80]!r} → "
                  f"{report.duration(left) if left else 'nothing'}")
        return left

    def do_boosters(self):
        machines.sticker_stack(self)               # nm_Boost : Sticker Stack, Wind Shrine, boosters
        machines.wind_shrine(self)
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
        """Lit le compteur de miel du jeu pour le miel par heure (chiffres appris, ou tesseract)."""
        if not self.vision.available():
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
        if self.vision.available():
            # fenêtre d'amulette laissée ouverte avant le lancement (le jeu la remontre en
            # rejoignant) : au démarrage, on garde toujours l'ancienne
            machines.amulet_prompt(self, "keep")
        if self.cfg.get("auto_claim_hive", True) and self.vision.available():
            self.set_phase("Checking your hive")
            if not self.has_hive():
                self.log("You don't have a hive yet: claiming one.")
                if not self.claim_hive():
                    return
                for _ in range(6):                  # elle réapparaît souvent juste après la ruche
                    if machines.amulet_prompt(self, "keep"):
                        break
                    self.wait(0.5)
        self.sample_honey()
        if self.bag_enabled():
            threading.Thread(target=self._bag_monitor, daemon=True).start()
        self.wh_status("Macro: Started", webhook.GREEN)
        while True:
            for slot in slots:
                if self.vision.available():
                    # fenêtre d'amulette restée ouverte (reconnexion…) : le réglage de cette
                    # amulette, reconnue à son titre (sinon le plus prudent des trois)
                    machines.amulet_prompt(self)
                self.close_bee_card()
                self.night.run()                    # nuit : Night Memory Match, Vicious Bee
                if self.bosses.mondo_due():
                    self.bosses.mondo()
                self.do_collects()
                self.bugrun.run()                   # nm_Bugrun : monstres, puis les boss
                self.bosses.run_due()
                self.planters.run()                 # nm_Planter (Manual Planters de Natro)
                self.do_boosters()
                self.gather(self.quests.next_slot() or slot)
                self.cycles += 1
                self.stats.cycles = self.cycles
                self.log(f"Cycle {self.cycles} done: {self.cycle_summary()}.")
                self.sample_honey()

    def run(self):
        self.finish_reason = ""
        if self.job is Engine.main_loop:
            self.start_disconnect_watch()
        try:
            if self.wait_for_game and not self.wait_game_loaded():
                return
            if self.job is Engine.main_loop:
                delay = float(self.cfg.get("start_delay_s", 3))
                from . import background
                if delay and self.screen.backend != background.LABEL:   # en arrière-plan : rien à faire passer devant
                    self.set_phase(f"Starting in {delay:.0f} s — bring Roblox to the front")
                    self.wait(delay)
            self.job(self)
        except StopMacro:
            pass
        except Disconnected:
            self.finish_reason = "disconnected"
            self.log("Roblox shows a disconnection message: rejoining.")
            self.debug_shot("disconnected")
            if getattr(self, "disconnect_kind", "") == "afk":
                self.alert("💤 Kicked from Roblox for being AFK (idle). Rejoining your private server…")
            else:
                self.alert("🔌 Disconnected from Roblox. Rejoining your private server…")
        except Exception as exc:  # noqa: BLE001
            if type(exc).__name__ in ("ConnectionClosedError", "BrokenPipeError", "ConnectionResetError"):
                self.log("The game screen was closed (Roblox crashed or gamescope stopped).")
                self.finish_reason = "disconnected"
                if not self._stop_ev.is_set():
                    self.alert("💥 Roblox closed (crash?). Rejoining your private server…")
                return
            import traceback
            self.log(f"Error: {exc}")
            self.log(traceback.format_exc(limit=3))
        finally:
            self.gather_check = None
            self.kb.release_all()
            self._stop_ev.set()
            if self.job is Engine.main_loop:
                if self.finish_reason == "disconnected":
                    self.stats.disconnects += 1
                else:
                    self.wh_status("Macro: Stopped", webhook.RED)
            if self.on_finish:
                self.on_finish(self)
