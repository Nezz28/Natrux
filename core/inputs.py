"""Clavier virtuel (uinput) et écoute du vrai clavier (evdev).

Passer par le noyau (uinput/evdev) fait marcher la macro sous Wayland ET X11,
contrairement à xdotool qui ne marche que sous X11.
"""
import select
import threading
import time

try:
    from evdev import AbsInfo, InputDevice, UInput, ecodes, list_devices
    EVDEV_OK = True
except ImportError:  # pragma: no cover
    EVDEV_OK = False

VIRTUAL_NAME = "ruche-macro-clavier"
MOUSE_NAME = "ruche-macro-souris"
POINTER_NAME = "ruche-macro-pointeur"
ABS_MAX = 65535


def code_of(name):
    """'KEY_W' -> 30"""
    return ecodes.ecodes[name]


def name_of(code):
    n = ecodes.KEY.get(code, str(code))
    return n[0] if isinstance(n, (list, tuple)) else n


BTN_LEFT = ecodes.BTN_LEFT if EVDEV_OK else 272


def pretty(name):
    """'KEY_W' -> 'W'"""
    return name.replace("KEY_", "") if name else "?"


class VirtualKeyboard:
    """Clavier virtuel qui envoie les touches au jeu (fenêtre au premier plan)."""

    def __init__(self):
        if not EVDEV_OK:
            raise RuntimeError("The python3-evdev module is not installed.")
        keys = [c for c in range(1, 249)]
        try:
            self.ui = UInput({ecodes.EV_KEY: keys}, name=VIRTUAL_NAME)
        except Exception as exc:  # noqa: BLE001  (OSError, UInputError…)
            raise RuntimeError(
                "Cannot open /dev/uinput (permissions). "
                "Run install.sh, then log out and back in."
            ) from exc
        # souris virtuelle (clic gauche maintenu pendant la récolte, comme Natro)
        try:
            self.mouse = UInput({ecodes.EV_KEY: [ecodes.BTN_LEFT, ecodes.BTN_RIGHT],
                                 ecodes.EV_REL: [ecodes.REL_X, ecodes.REL_Y, ecodes.REL_WHEEL]},
                                name=MOUSE_NAME)
        except Exception:  # noqa: BLE001
            self.mouse = None
        # pointeur absolu (comme une tablette / la souris d'une VM) : permet de cliquer à un
        # endroit précis de l'écran sous Wayland (journal des quêtes, dialogues des PNJ)
        try:
            info = AbsInfo(value=0, min=0, max=ABS_MAX, fuzz=0, flat=0, resolution=0)
            self.pointer = UInput({ecodes.EV_KEY: [ecodes.BTN_LEFT, ecodes.BTN_RIGHT],
                                   ecodes.EV_ABS: [(ecodes.ABS_X, info), (ecodes.ABS_Y, info)],
                                   ecodes.EV_REL: [ecodes.REL_WHEEL]},
                                  name=POINTER_NAME)
        except Exception:  # noqa: BLE001
            self.pointer = None
        self.lock = threading.Lock()
        self.held = set()

    def _dev(self, code):
        if code in (ecodes.BTN_LEFT, ecodes.BTN_RIGHT):
            return self.mouse
        return self.ui

    def down(self, code):
        with self.lock:
            dev = self._dev(code)
            if dev is None:
                return
            dev.write(ecodes.EV_KEY, code, 1)
            dev.syn()
            self.held.add(code)

    def up(self, code):
        with self.lock:
            dev = self._dev(code)
            if dev is None:
                return
            dev.write(ecodes.EV_KEY, code, 0)
            dev.syn()
            self.held.discard(code)

    def tap(self, code, hold=0.06):
        self.down(code)
        time.sleep(hold)
        self.up(code)

    # ----- pointeur absolu (fx, fy = position de 0 à 1 sur l'écran) -----
    def move_to(self, fx, fy):
        if not self.pointer:
            return False
        x = round(min(max(fx, 0.0), 1.0) * ABS_MAX)
        y = round(min(max(fy, 0.0), 1.0) * ABS_MAX)
        with self.lock:
            # petit aller-retour pour que le compositeur voie bien un mouvement
            self.pointer.write(ecodes.EV_ABS, ecodes.ABS_X, max(x - 1, 0))
            self.pointer.write(ecodes.EV_ABS, ecodes.ABS_Y, y)
            self.pointer.syn()
            self.pointer.write(ecodes.EV_ABS, ecodes.ABS_X, x)
            self.pointer.syn()
        return True

    def click(self, hold=0.05):
        if not self.pointer:
            return
        with self.lock:
            self.pointer.write(ecodes.EV_KEY, ecodes.BTN_LEFT, 1)
            self.pointer.syn()
        time.sleep(hold)
        with self.lock:
            self.pointer.write(ecodes.EV_KEY, ecodes.BTN_LEFT, 0)
            self.pointer.syn()

    def wheel(self, notches):
        """notches > 0 : molette vers le haut, < 0 : vers le bas (un cran à la fois)."""
        dev = self.pointer or self.mouse
        if not dev:
            return
        step = 1 if notches > 0 else -1
        for _ in range(abs(int(notches))):
            with self.lock:
                dev.write(ecodes.EV_REL, ecodes.REL_WHEEL, step)
                dev.syn()
            time.sleep(0.03)

    def release_all(self):
        for c in list(self.held):
            self.up(c)

    def close(self):
        try:
            self.release_all()
            self.ui.close()
            if self.mouse:
                self.mouse.close()
            if self.pointer:
                self.pointer.close()
        except Exception:
            pass


class InputListener(threading.Thread):
    """Écoute tous les claviers physiques : raccourcis F1/F2/F3…, enregistrement de trajets,
    détection d'une touche. Ignore notre propre clavier virtuel."""

    def __init__(self, on_hotkey):
        super().__init__(daemon=True)
        self.on_hotkey = on_hotkey          # fonction(nom_touche)
        self.hotkeys = set()                # noms 'KEY_F1'...
        self.recording = None               # liste d'événements en cours d'enregistrement
        self.rec_t0 = 0.0
        self.capture_next = None            # fonction(nom) pour "Détecter"
        self.devices = []
        self.running = True
        self.error = None

    def _open_devices(self):
        devs = []
        for path in list_devices():
            try:
                d = InputDevice(path)
            except OSError:
                continue
            caps = d.capabilities().get(ecodes.EV_KEY, [])
            if d.name == VIRTUAL_NAME or ecodes.KEY_A not in caps:
                d.close()
                continue
            devs.append(d)
        return devs

    def run(self):
        if not EVDEV_OK:
            self.error = "python3-evdev missing"
            return
        self.devices = self._open_devices()
        if not self.devices:
            self.error = ("No readable keyboard: add yourself to the 'input' group "
                          "(install.sh), then log back in.")
            return
        last_scan = time.time()
        while self.running:
            if time.time() - last_scan > 10:  # clavier branché/débranché
                for d in self.devices:
                    try:
                        d.close()
                    except Exception:
                        pass
                self.devices = self._open_devices()
                last_scan = time.time()
            if not self.devices:
                time.sleep(1)
                continue
            try:
                r, _, _ = select.select(self.devices, [], [], 0.5)
            except (OSError, ValueError):
                last_scan = 0
                continue
            for dev in r:
                try:
                    for ev in dev.read():
                        if ev.type == ecodes.EV_KEY:
                            self._handle(ev.code, ev.value)
                except OSError:
                    last_scan = 0

    def _handle(self, code, value):
        name = name_of(code)
        if value == 2:  # répétition automatique
            return
        if name in self.hotkeys:
            if value == 1:
                self.on_hotkey(name)
            return
        if value == 1 and self.capture_next:
            cb, self.capture_next = self.capture_next, None
            cb(name)
            return
        if self.recording is not None:
            self.recording.append([round(time.time() - self.rec_t0, 4), code, value])

    def start_recording(self):
        self.rec_t0 = time.time()
        self.recording = []

    def stop_recording(self):
        events, self.recording = self.recording or [], None
        # relâcher à la fin toute touche restée appuyée
        held = {}
        for t, c, v in events:
            held[c] = v
        end = round(time.time() - self.rec_t0, 4)
        for c, v in held.items():
            if v == 1:
                events.append([end, c, 0])
        return events

    def stop(self):
        self.running = False
