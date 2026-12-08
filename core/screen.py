"""Capture d'écran (X11 ou Wayland) et lecture de la barre du sac."""
import os
import shutil
import subprocess
import tempfile

from PIL import Image

from core import background, pwcapture

BACKENDS = ["auto", pwcapture.LABEL, "mss (X11)", "spectacle (KDE)", "gnome-screenshot", "grim", "none"]


def _session():
    return os.environ.get("XDG_SESSION_TYPE", "").lower()


def resolve_backend(choice):
    if choice != "auto":
        return choice
    if _session() == "x11":
        try:
            import mss  # noqa: F401
            return "mss (X11)"
        except ImportError:
            pass
    if _session() == "wayland" and pwcapture.available():
        return pwcapture.LABEL          # partage d'écran PipeWire (comme OBS) : rapide
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    if shutil.which("spectacle") and ("kde" in desktop or not desktop):
        return "spectacle (KDE)"
    if shutil.which("gnome-screenshot") and "gnome" in desktop:
        return "gnome-screenshot"
    if shutil.which("grim"):
        return "grim"
    if shutil.which("spectacle"):
        return "spectacle (KDE)"
    return "none"


class Screen:
    def __init__(self, choice="auto"):
        self.backend = resolve_backend(choice)
        self.last_error = None

    def available(self):
        if self.backend == background.LABEL:
            return background.session().ready
        if self.backend == pwcapture.LABEL:
            return pwcapture.available()
        return self.backend != "none"

    def note(self):
        """Avertissement éventuel sur la capture (ex. format d'image avec perte)."""
        cap = (background.session().capture if self.backend == background.LABEL
               else pwcapture.capture() if self.backend == pwcapture.LABEL else None)
        return cap.error if cap is not None and getattr(cap, "yuv_fallback", False) else None

    def grab(self):
        """Renvoie une image PIL RGB de tout l'écran, ou None."""
        try:
            if self.backend == background.LABEL:
                return background.session().capture.grab()
            if self.backend == pwcapture.LABEL:
                return pwcapture.capture().grab()
            if self.backend == "mss (X11)":
                import mss
                factory = getattr(mss, "MSS", None) or mss.mss
                with factory() as s:
                    shot = s.grab(s.monitors[0])
                    return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
            cmd_for = {
                "spectacle (KDE)": lambda p: ["spectacle", "-b", "-n", "-f", "-o", p],
                "gnome-screenshot": lambda p: ["gnome-screenshot", "-f", p],
                "grim": lambda p: ["grim", p],
            }
            if self.backend in cmd_for:
                fd, path = tempfile.mkstemp(suffix=".png", prefix="ruche_")
                os.close(fd)
                try:
                    subprocess.run(cmd_for[self.backend](path), timeout=15,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    if os.path.getsize(path) == 0:
                        raise RuntimeError("empty capture")
                    with Image.open(path) as im:
                        return im.convert("RGB")
                finally:
                    try:
                        os.remove(path)
                    except OSError:
                        pass
        except Exception as exc:  # noqa: BLE001
            self.last_error = str(exc)
        return None


def _avg(img, x, y):
    """Couleur moyenne d'un carré 3x3 autour de (x, y)."""
    w, h = img.size
    rs = gs = bs = n = 0
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            px = min(max(x + dx, 0), w - 1)
            py = min(max(y + dy, 0), h - 1)
            r, g, b = img.getpixel((px, py))[:3]
            rs += r; gs += g; bs += b; n += 1
    return (rs // n, gs // n, bs // n)


class BagMeter:
    """Lit le remplissage du sac en comparant la barre à son état « vide » calibré."""

    def __init__(self, bag_cfg):
        self.cfg = bag_cfg

    def ready(self):
        c = self.cfg
        return bool(c.get("p1") and c.get("p2") and c.get("empty_ref"))

    def points(self):
        (x1, y1), (x2, y2) = self.cfg["p1"], self.cfg["p2"]
        n = max(int(self.cfg.get("points", 40)), 5)
        return [(round(x1 + (x2 - x1) * i / (n - 1)), round(y1 + (y2 - y1) * i / (n - 1)))
                for i in range(n)]

    def sample(self, img):
        return [list(_avg(img, x, y)) for x, y in self.points()]

    def calibrate_empty(self, img):
        self.cfg["empty_ref"] = self.sample(img)

    def percent(self, img):
        if not self.ready() or img is None:
            return None
        ref = self.cfg["empty_ref"]
        cur = self.sample(img)
        if len(ref) != len(cur):
            return None
        thr = self.cfg.get("threshold", 60)
        diff = [sum(abs(a - b) for a, b in zip(c, r)) > thr for c, r in zip(cur, ref)]
        return round(100 * sum(diff) / len(diff))
