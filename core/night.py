"""Nuit, Night Memory Match et Vicious Bee (Stinger Hunt), comme Natro : nm_CheckNight
(background.ahk), nm_Night, nm_confirmNight, nm_locateVB, nm_killVB, nm_VBCheck."""
import time

from . import memorymatch
from .inputs import BTN_LEFT
from .machines import img
from .vision import count_blocks, find

# bitmaps["night"] et bitmaps["confirm_night"] de Natro : des carrés de couleur unie
NIGHT_COLORS = [(0x17, 0x48, 0x1F), (0x11, 0x47, 0x1D)]
CONFIRM_COLORS = [(0x56, 0x64, 0x6B), (0x17, 0x48, 0x1F)]
DAY_IMAGES = ["ground", "dande", "stump", "pa", "clovb", "beesmas", "ant"]

# nm_locateVB : champs, abeilles minimum, passages, distances (en cases)
VB_FIELDS = [
    ("Pepper", 35, 1, 20, 7, 10, 7),
    ("Mountain Top", 25, 2, 17, 5.5, 8.5, 10.5),
    ("Rose", 15, 2, 13, 6, 6.5, 12),
    ("Cactus", 15, 1, 26, 5.5, 13, 3.7),
    ("Spider", 5, 2, 21, 5.7, 10.5, 9.5),
    ("Clover", 0, 2, 22, 5.7, 11, 10),
]


class Night:
    def __init__(self, e):
        self.e = e
        self.confidence = 0
        self.last_detected = 0
        self.pending = False

    @property
    def cfg(self):
        return self.e.cfg.setdefault("stinger", {
            "enabled": False, "daily_bonus": False, "last_killed": 0,
            "fields": {f[0]: True for f in VB_FIELDS}})

    def wanted(self):
        nmm = self.e.cfg["collects"].get("nightmm", {})
        return self.cfg.get("enabled") or nmm.get("enabled")

    # ------------------------------------------------------------ détection (toutes les quelques s)
    def check(self, f):
        """nm_CheckNight : regarde la moitié basse de l'écran (herbe sombre = nuit)."""
        if f is None or not self.wanted():
            return
        H, W = f.shape[:2]
        low = f[H // 2:]
        day = False
        for name in DAY_IMAGES:
            if find(low, img(f"night/day__{name}"), 4) is not None:
                day = True
                break
        if not day:
            if any(count_blocks(low, c, 4, 5, 5, 1) for c in NIGHT_COLORS) and self.confidence < 6:
                self.confidence += 1
            elif self.confidence > 1:
                self.confidence -= 2
        now = time.time()
        if self.confidence >= 6 or now - self.last_detected < 300:
            self.confidence = 0
            if now - self.last_detected > 300:
                self.last_detected = now
                self.pending = True
                self.e.log("Night detected.")

    # ------------------------------------------------------------ nm_Night
    def run(self):
        if not self.pending:
            return
        self.pending = False
        if not self.confirm():
            return
        nmm = self.e.cfg["collects"].get("nightmm", {})
        if nmm.get("enabled") and memorymatch.due(self.e, "Night"):
            memorymatch.play(self.e, "Night")
        self.vicious_bee()

    def confirm(self):
        e = self.e
        e.reset_character(convert=False)
        e.set_phase("Confirming night")
        for _ in range(10):
            e.tap("rot_up")
        for _ in range(7):
            e.tap("zoom_out")
            e.wait(0.025)
        f = e.frame()
        night = False
        if f is not None:
            H, W = f.shape[:2]
            area = e.vision.sub(f, 300, H // 2 + 50, W - 600, H // 2 - 50)
            night = any(count_blocks(area, c, 0, 10, 10, 1) for c in CONFIRM_COLORS)
        for _ in range(4):
            e.tap("rot_down")
        e.log("Night confirmed." if night else "Not night after all.")
        return night

    # ------------------------------------------------------------ Vicious Bee
    def _chat(self):
        """Ouvre le chat (« / » puis Entrée) : c'est là que le jeu annonce la Vicious Bee."""
        e = self.e
        e.tap("chat")
        e.wait(0.05)
        e.tap("confirm")

    def vb_check(self):
        """nm_VBCheck : message « Vicious Bee » (trouvée / vaincue) dans le chat, en haut à droite."""
        e = self.e
        if time.time() - getattr(self, "_chat_t", 0) >= 40:
            self._chat()
            self._chat_t = time.time()
        f = e.frame()
        if f is None:
            return None
        H, W = f.shape[:2]
        oy = e.vision.oy(f)
        w = 475 if W >= 1195 else int(W / 2.5)
        h = 334 if H >= 1156 else int(H / 3.464)
        area = e.vision.sub(f, W - 8 - w, oy + 40, w, h)
        for n in (2, 3):
            if find(area, img(f"kill/viciousbee__dead__{n}"), 5) is not None:
                return "dead"
        for n in (2, 3):
            if find(area, img(f"kill/viciousbee__found__{n}"), 5) is not None:
                return "found"
        return None

    def walk_check(self, steps, search=True):
        """Marche en surveillant le chat. Renvoie "found", "dead" ou None."""
        e = self.e
        for tiles, dirs in steps:
            if tiles == "sleep":
                e.wait(dirs)
                continue
            e.nm_walk(tiles, *dirs)
            r = self.vb_check()
            if r == "dead" or (r == "found" and search):
                return r
        return None

    def kill(self, field, start):
        e = self.e
        e.set_phase(f"Attacking the Vicious Bee ({field})")
        battle = [(4, ("forward",)), ("sleep", 1), (4, ("right",)), ("sleep", 1), (4, ("back",)),
                  ("sleep", 1), (4, ("left",))]
        while time.time() - start <= 300:
            if self.walk_check(battle, search=False) == "dead":
                return True
        e.log("Vicious Bee: 5 min without killing it, giving up.")
        return False

    def vicious_bee(self):
        c = self.cfg
        e = self.e
        if not c.get("enabled"):
            return
        if c.get("daily_bonus") and time.time() - c.get("last_killed", 0) < 79200:
            return
        bees = int(e.cfg.get("hive_bees", 50))
        start = time.time()
        checked = 0
        e.log("Vicious Bee hunt.")
        for field, need, reps, lr, fb, init_r, init_f in VB_FIELDS:
            if not c["fields"].get(field, True) or need >= bees:
                continue
            if time.time() - start > 300:
                break
            checked += 1
            e.reset_character(convert=False)
            e.wait(2)
            e.set_phase(f"Vicious Bee: searching {field}")
            e.goto_field(field)
            if not e.cfg.get("disable_tool_use"):
                e.kb.down(BTN_LEFT)
            try:
                plans = [[(init_r, ("right",)), (init_f, ("forward",))]] + \
                    [[(lr, ("left",)), (fb, ("back",)), (lr, ("right",)), (fb, ("back",))]] * reps + \
                    [[(lr, ("left",))]]
                for steps in plans:
                    r = self.walk_check(steps)
                    if r == "found":
                        e.log(f"Vicious Bee found in {field}!")
                        if self.kill(field, time.time()):
                            self._killed(start, checked)
                        return
                    if r == "dead":
                        e.log("Vicious Bee already killed by someone else.")
                        return
            finally:
                e.kb.up(BTN_LEFT)
        e.log(f"Vicious Bee not found ({checked} fields checked).")

    def _killed(self, start, checked):
        self.cfg["last_killed"] = time.time()
        self.e.cfg["vicious_kills"] = int(self.e.cfg.get("vicious_kills", 0)) + 1
        self.e.stats.vic_kills += 1
        self.e.save_cfg()
        t = int(time.time() - start)
        self.e.log(f"Vicious Bee defeated! ({t // 60}:{t % 60:02d}, {checked} fields checked)")
        try:
            self.e.wh_status(f"Vicious Bee: killed\nTime {t // 60:02d}:{t % 60:02d} · fields checked {checked}",
                             0x22C55E)
        except Exception:  # noqa: BLE001
            pass
