"""Mode arrière-plan : Roblox (Sober) tourne dans son propre écran virtuel (gamescope).

- gamescope crée un petit écran séparé (fenêtre, ou invisible avec --backend headless) ;
- Sober y est lancé (orienté vers X11, permissions intactes) et rejoint Bee Swarm Simulator ;
- les touches et les clics sont envoyés DANS cet écran (extension XTest), pas dans la session :
  le vrai clavier et la vraie souris restent libres pour faire autre chose ;
- l'image vient du flux PipeWire que gamescope publie lui-même (pas de fenêtre de partage).
"""
import os
import re
import shlex
import shutil
import subprocess
import threading
import time

from . import config as C
from .distro import family, install_hint
from .pwcapture import PipeWireCapture

LABEL = "gamescope (background)"
SOBER = "org.vinegarhq.Sober"
BSS_PLACE = "1537690962"                                       # Bee Swarm Simulator
BSS_URL = f"roblox://experiences/start?placeId={BSS_PLACE}"

_CODE_RE = re.compile(r"^[A-Za-z0-9_-]{4,200}$")


def join_link(text):
    """Lien Roblox à ouvrir : Bee Swarm, ou ton serveur privé.
    Accepte https://www.roblox.com/share?code=…&type=Server (nouveaux liens),
    https://www.roblox.com/games/…?privateServerLinkCode=… (anciens liens) ou un lien roblox://."""
    from urllib.parse import parse_qs, urlparse
    text = (text or "").strip()
    if not text:
        return BSS_URL
    u = urlparse(text)
    q = {k: v[0] for k, v in parse_qs(u.query).items()}
    if u.scheme == "roblox":
        return text
    if u.scheme in ("http", "https") and u.netloc.endswith("roblox.com"):
        if "privateServerLinkCode" in q and _CODE_RE.match(q["privateServerLinkCode"]):
            m = re.search(r"/games/(\d+)", u.path)
            place = m.group(1) if m else BSS_PLACE
            return f"roblox://experiences/start?placeId={place}&linkCode={q['privateServerLinkCode']}"
        if u.path.rstrip("/").endswith("/share") and _CODE_RE.match(q.get("code", "")):
            kind = q.get("type", "Server") if q.get("type", "Server").isalnum() else "Server"
            return f"roblox://navigation/share_links?code={q['code']}&type={kind}"
    raise ValueError("this doesn't look like a Roblox private server link")

BTN_LEFT, BTN_RIGHT = 272, 273                                # codes evdev (comme inputs.py)


def _run(cmd, timeout=10):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


def check():
    """Ce qui manque pour le mode arrière-plan (liste vide = tout est prêt)."""
    missing = []
    if not shutil.which("gamescope"):
        missing.append(f"gamescope ({install_hint('gamescope')}; Debian 13 and Ubuntu 24.04 don't have it)"
                       if family() == "apt" else f"gamescope ({install_hint('gamescope')})")
    else:
        r = _run(["gamescope", "--help"])           # Debian 12 : trop ancien, pas d'écran invisible
        if r is not None and "--backend" not in (r.stdout or "") + (r.stderr or ""):
            missing.append("a newer gamescope (yours has no --backend option)")
    r = _run(["flatpak", "info", SOBER]) if shutil.which("flatpak") else None
    if r is None or r.returncode != 0:
        missing.append("Sober (flatpak)")
    try:
        import Xlib.display  # noqa: F401
        from Xlib.ext import xtest  # noqa: F401
    except ImportError:
        missing.append(f"python3-xlib ({install_hint('python3-xlib')})")
    from . import pwcapture
    ok, why = pwcapture.deps()
    if not ok:
        missing.append(why)
    return missing


# ---------------------------------------------------------------- clavier / souris (XTest)
class XTestInput:
    """Même interface que inputs.VirtualKeyboard, mais vers l'écran de gamescope uniquement."""

    def __init__(self, display, xauth=None):
        if xauth:
            os.environ["XAUTHORITY"] = xauth
        from Xlib import X, display as xdisplay
        from Xlib.ext import xtest
        self.X, self.xtest = X, xtest
        self.d = xdisplay.Display(display)
        if not self.d.has_extension("XTEST"):
            raise RuntimeError("the game screen has no XTEST extension")
        self.root = self.d.screen().root
        self.lock = threading.Lock()
        self.held = set()
        self.pointer = True
        self.mouse = True

    def _send(self, kind, detail=0, **kw):
        self.xtest.fake_input(self.d, kind, detail, **kw)
        self.d.sync()

    def _press(self, code, press):
        X = self.X
        if code in (BTN_LEFT, BTN_RIGHT):
            self._send(X.ButtonPress if press else X.ButtonRelease, 1 if code == BTN_LEFT else 3)
        else:
            self._send(X.KeyPress if press else X.KeyRelease, int(code) + 8)   # evdev → X

    def down(self, code):
        with self.lock:
            self._press(code, True)
            self.held.add(code)

    def up(self, code):
        with self.lock:
            self._press(code, False)
            self.held.discard(code)

    def tap(self, code, hold=0.06):
        self.down(code)
        time.sleep(hold)
        self.up(code)

    def release_all(self):
        for c in list(self.held):
            self.up(c)

    def move_to(self, fx, fy):
        with self.lock:
            g = self.root.get_geometry()
            x = round(min(max(fx, 0.0), 1.0) * (g.width - 1))
            y = round(min(max(fy, 0.0), 1.0) * (g.height - 1))
            self._send(self.X.MotionNotify, 0, x=x, y=y)
        return True

    def click(self, hold=0.05):
        with self.lock:
            self._send(self.X.ButtonPress, 1)
        time.sleep(hold)
        with self.lock:
            self._send(self.X.ButtonRelease, 1)

    def wheel(self, notches):
        button = 4 if notches > 0 else 5
        for _ in range(abs(int(notches))):
            with self.lock:
                self._send(self.X.ButtonPress, button)
                self._send(self.X.ButtonRelease, button)
            time.sleep(0.03)

    def close(self):
        try:
            self.release_all()
            self.d.close()
        except Exception:  # noqa: BLE001
            pass


# ---------------------------------------------------------------- image (PipeWire de gamescope)
class GamescopeCapture(PipeWireCapture):
    """Lit directement le flux PipeWire de gamescope (pas de portail, pas de fenêtre)."""

    def __init__(self, node_getter):
        super().__init__()
        self._node_getter = node_getter

    def _open_stream(self, forget_token=False):
        node = self._node_getter()
        if node is None:
            raise RuntimeError("gamescope's video stream isn't available (is the game screen running?)")
        return None, node

    def _close_session(self):
        self._session = None


# ---------------------------------------------------------------- session
class Session:
    def __init__(self):
        self.proc = None
        self.display = None
        self.xauth = None
        self.node = None
        self.input = None
        self.capture = GamescopeCapture(lambda: self.node)
        self.error = None
        self.log_file = os.path.join(C.SETTINGS_DIR, "gamescope.log")
        self._env_file = os.path.join(C.SETTINGS_DIR, "gamescope.env")
        self._lock = threading.Lock()

    @property
    def running(self):
        return self.proc is not None and self.proc.poll() is None

    @property
    def ready(self):
        return self.running and self.input is not None and self.node is not None

    def start(self, width=1280, height=720, visible=True, log=print, join_bss=True, join_url=None):
        """Lance gamescope + Sober. Bloquant (jusqu'à ~60 s) : à appeler hors de l'interface."""
        with self._lock:
            if self.running:
                return True
            missing = check()
            if missing:
                raise RuntimeError("missing: " + ", ".join(missing))
            os.makedirs(C.SETTINGS_DIR, exist_ok=True)
            for f in (self._env_file,):
                try:
                    os.remove(f)
                except OSError:
                    pass
            # Sober garde ses permissions (sinon il affiche « Permission Update Required ») ;
            # on l'oriente seulement vers l'écran X11 de gamescope : socket Wayland introuvable
            # + SDL en X11.
            sober = ["flatpak", "run", "--env=WAYLAND_DISPLAY=ruche-no-wayland",
                     "--env=SDL_VIDEODRIVER=x11", SOBER] + ([join_url or BSS_URL] if join_bss else [])
            # chaque morceau est protégé (shlex.quote) : un chemin avec espaces ou guillemets
            # ne peut pas casser ni détourner la commande
            inner = (f'printf "%s\\n%s\\n" "$DISPLAY" "$XAUTHORITY" > {shlex.quote(self._env_file)}; '
                     f"exec {shlex.join(sober)}")
            # -r 60 : 60 images/s maximum (sinon gamescope suit l'écran, ex. 240 Hz : très lourd
            # quand la fenêtre a le focus, et la macro n'a pas besoin de plus)
            base = ["gamescope", "-w", str(width), "-h", str(height), "-W", str(width), "-H", str(height),
                    "-r", "60"]
            # fenêtre : celle de gamescope par défaut (la fenêtre SDL capture la souris quand Roblox
            # masque le curseur : impossible d'en sortir). Le -r 60 évite qu'elle fige.
            backends = [["--backend", "headless"]] if not visible else [[]]
            for i, extra in enumerate(backends):
                cmd = base + extra + ["--", "sh", "-c", inner]
                log("Starting the game screen: " + " ".join(cmd[:-1]) + " …")
                self.node = self.display = self.input = None
                try:
                    os.remove(self._env_file)
                except OSError:
                    pass
                logf = open(self.log_file, "w", encoding="utf-8")
                self.proc = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT,
                                             start_new_session=True)
                deadline = time.monotonic() + 60
                stopped = False
                while time.monotonic() < deadline:
                    if self.proc.poll() is not None:
                        stopped = True
                        break
                    if self.display is None and os.path.exists(self._env_file):
                        with open(self._env_file, encoding="utf-8") as f:
                            lines = f.read().splitlines() + ["", ""]
                        self.display, self.xauth = lines[0] or None, lines[1] or None
                    if self.node is None:
                        self.node = self._find_node()
                    if self.display and self.node is not None:
                        break
                    time.sleep(0.5)
                if not stopped:
                    break
                if i + 1 < len(backends):
                    log(f"gamescope didn't start that way ({self._tail()}), trying the default window…")
                    continue
                raise RuntimeError(f"gamescope stopped (see {self.log_file}): {self._tail()}")
            if not self.display:
                self.stop()
                raise RuntimeError("couldn't find the game screen's display")
            if self.node is None:
                self.stop()
                raise RuntimeError(f"gamescope didn't publish a video stream (see {self.log_file})")
            for _ in range(20):                     # Xwayland peut mettre un instant à accepter
                try:
                    self.input = XTestInput(self.display, self.xauth)
                    break
                except Exception as exc:  # noqa: BLE001
                    self.error = str(exc)
                    time.sleep(0.5)
            if self.input is None:
                self.stop()
                raise RuntimeError(f"couldn't send keys to the game screen: {self.error}")
            log(f"Game screen ready (display {self.display}, video node {self.node}).")
            return True

    def _tail(self):
        try:
            with open(self.log_file, encoding="utf-8", errors="replace") as f:
                return " | ".join(f.read().strip().splitlines()[-3:])
        except OSError:
            return ""

    def _find_node(self):
        try:
            with open(self.log_file, encoding="utf-8", errors="replace") as f:
                m = re.findall(r"stream available on node ID:\s*(\d+)", f.read())
            if m:
                return int(m[-1])
        except OSError:
            pass
        return None

    def stop(self):
        try:
            self.capture.stop()
        except Exception:  # noqa: BLE001
            pass
        if self.input:
            self.input.close()
            self.input = None
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, 15)
                self.proc.wait(5)
            except Exception:  # noqa: BLE001
                try:
                    os.killpg(self.proc.pid, 9)
                except Exception:  # noqa: BLE001
                    pass
        if self.proc is not None and shutil.which("flatpak"):
            _run(["flatpak", "kill", SOBER])     # au cas où Sober survit à gamescope
        self.proc = None
        self.node = self.display = None


_session = Session()


def session():
    return _session
