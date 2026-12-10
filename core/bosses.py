"""Boss de Natro Macro : Mondo Chick (nm_Mondo), King Beetle, Stump Snail et Coconut Crab
(partie boss de nm_Bugrun). Trajets et timings repris de Natro.

Sous Sober, les textes de Natro (« King », « Crab », « Mondo ») n'ont pas la même taille
qu'avec Roblox sous Windows : la macro repère surtout les boss à leur barre de vie (verte /
rouge foncé, comme nm_HealthDetection), et cherche aussi les textes à plusieurs tailles.
"""
import random
import time

from . import webhook
from .inputs import BTN_LEFT
from . import machines
from .vision import find_any_scale, health_bars

# (id, nom, temps de réapparition en secondes)
BOSSES = [
    ("king_beetle", "King Beetle", 86400),     # 24 h
    ("stump_snail", "Stump Snail", 345600),    # 4 jours
    ("coco_crab", "Coconut Crab", 129600),     # 1,5 jour
]
RESPAWN = {bid: s for bid, _, s in BOSSES}
NAMES = {bid: n for bid, n, _ in BOSSES}
MONDO_MODES = ["Off", "Buff", "Kill"]
MONDO_LOOT = ["Left", "Right", "Random", "Ignore"]


class BossManager:
    def __init__(self, engine):
        self.e = engine

    # ------------------------------------------------------------ outils
    @property
    def cfg(self):
        return self.e.cfg

    def mf(self):
        """MoveSpeedFactor de Natro."""
        return round(18 / max(float(self.cfg["move_speed"]), 1.0), 2)

    def st(self, bid):
        return self.cfg.setdefault("bosses", {}).setdefault(bid, {"enabled": False, "last": 0})

    def due(self, bid):
        st = self.st(bid)
        return bool(st.get("enabled")) and time.time() - float(st.get("last", 0)) > RESPAWN[bid]

    def retry_in(self, bid, seconds):
        """Revenir dans `seconds` (comme Natro : 2 h si absent, 30 min si pas fini)."""
        self.st(bid)["last"] = time.time() - RESPAWN[bid] + seconds
        self.e.save_cfg()

    def killed(self, name, bid=None):
        if bid:
            self.st(bid)["last"] = time.time()
        self.cfg["boss_kills"] = int(self.cfg.get("boss_kills", 0)) + 1
        self.e.stats.boss_kills += 1
        self.e.save_cfg()
        self.e.log(f"{name} defeated!")
        webhook.send(self.cfg.get("webhook_url"), f"⚔️ {name} defeated.")

    def bars(self, right_half=False):
        f = self.e.frame()
        return [] if f is None else health_bars(f, right_half)

    def wait_bars(self, tries=20, gap=0.25, right_half=False):
        for _ in range(tries):
            b = self.bars(right_half)
            if b:
                return b
            self.e.wait(gap)
        return []

    def text_seen(self, name, variation=50):
        """Texte de Natro (notification en bas à droite), cherché à plusieurs tailles."""
        f = self.e.frame()
        if f is None:
            return False
        H, W = f.shape[:2]
        return find_any_scale(f[H // 2:, W // 2:], "bosses/" + name, variation) is not None

    def move(self, ms, *dirs):
        self.e.nm_move(ms * self.mf(), *dirs)

    def rot(self, action, n=1):
        self.e.send_keys(f"{{{self.e.k(action)} {n}}}")

    def loot(self, length, reps, direction):
        """nm_loot : allers-retours sur `length` tuiles, décalés de 1,5 tuile."""
        for _ in range(reps):
            self.e.nm_walk(length, "forward")
            self.e.nm_walk(1.5, direction)
            self.e.nm_walk(length, "back")
            self.e.nm_walk(1.5, direction)

    def ready(self):
        if self.e.vision.available():
            return True
        self.e.warn_once("bosses", "Bosses need screen detection: skipped.")
        return False

    # ------------------------------------------------------------ boss (entre deux récoltes)
    def run_due(self):
        if not any(self.due(bid) for bid, _, _ in BOSSES) or not self.ready():
            return
        for bid, _, _ in BOSSES:
            if self.due(bid):
                getattr(self, bid)()

    def vision_ok(self):
        return self.e.vision.available()

    def keep_amulet(self, kind):
        """Nouvelle amulette (King Beetle, Shell du Stump Snail) : selon le réglage de l'amulette
        (Keep old, Best one, I choose)."""
        for _ in range(6):                      # la fenêtre peut mettre un peu à venir
            if machines.amulet_prompt(self.e, None, kind):
                return True
            self.e.wait(0.5)
        return False

    def king_beetle(self):
        e, name = self.e, "King Beetle"
        for attempt in range(2):
            e.reset_character(convert=False)
            e.set_phase(f"{name}: going to the lair")
            if not e.goto_field("Blue Flower"):
                break
            self.move(5000, "right", "forward")
            self.move(4000, "forward")
            self.rot("rot_right", 2)
            e.wait(1)
            # entrée du repaire
            e.nm_walk(5, "right")
            e.tap("jump", 0.2)
            e.nm_walk(3, "right")
            e.nm_walk(5, "right", "forward")
            self.rot("rot_left", 2)
            e.set_phase(f"{name}: searching")
            if not self.wait_bars(20, 0.25, right_half=True):
                e.log(f"{name} not found" + (": trying again in 2 h." if attempt else ", trying again."))
                if attempt:
                    self.retry_in("king_beetle", 7200)
                    return
                continue
            e.set_phase(f"{name}: fighting")
            e.wait(2)
            if self._king_fight():
                self.keep_amulet("King Beetle")
                e.set_phase(f"{name}: looting")
                self.loot(13.5, 7, "right")
                self.keep_amulet("King Beetle")
                self.killed(name, "king_beetle")
                return
        self.retry_in("king_beetle", 1800)
        e.log(f"[!] {name} not defeated: trying again in 30 min.")

    def _king_fight(self):
        """Esquives de Natro ; après chaque déplacement, le boss est-il mort ?"""
        e = self.e
        dead = lambda: self.text_seen("king", 25)  # noqa: E731
        steps = [
            ([], [(1000, "back", "right"), (2500, "back"), (500, "right")]),
            ([(2000, "back"), 1], [(1000, "back", "right"), (1000, "back"), (500, "right")]),
            ([(2000, "right"), 0.1], [(1500, "back"), (1000, "left")]),
            ([(2000, "back"), 1], [(1250, "forward"), (1000, "left")]),
            ([(2000, "right"), 1], [(1250, "forward"), (2000, "left")]),
            ([(2000, "back", "right")], [(2500, "forward", "left"), (2500, "left")]),
            ([(2000, "back", "right")], [(2500, "forward", "left"), (2500, "left")]),
        ]
        for moves, after in steps:
            for m in moves:
                if isinstance(m, tuple):
                    self.move(*m)
                else:
                    e.wait(m)
            if dead():
                for m in after:
                    self.move(*m)
                return True
        # on attend sur place (5 min max) : texte de Natro, ou plus de barre de vie depuis 10 s
        e.wait(0.5)
        self.rot("rot_left")
        seen = time.monotonic()
        for _ in range(300):
            if self.bars(right_half=True):
                seen = time.monotonic()
            if dead() or time.monotonic() - seen > 10:
                self.rot("rot_right")
                self.move(3500, "forward", "left")
                self.move(2500, "left")
                return True
            e.wait(1)
        self.rot("rot_right")
        return False

    def stump_snail(self):
        e, name = self.e, "Stump Snail"
        mins = float(self.cfg.get("snail_mins", 10))
        e.reset_character(convert=False)
        e.set_phase(f"{name}: going to Stump")
        if not e.goto_field("Stump"):
            return
        e.set_phase(f"{name}: searching")
        found = self.wait_bars(20, 0.15)
        e.nm_walk(1, "forward")
        if not found:
            e.log(f"{name} not found: trying again in 2 h.")
            self.retry_in("stump_snail", 7200)
            return
        e.set_phase(f"{name}: fighting" + (f" ({mins:.0f} min)" if mins else ""))
        e.tap("sprinkler")
        self.rot("rot_up", 2)
        start = seen = time.monotonic()
        square = [(2.5, ("right",)), (2.5, ("forward",)), (2.5, ("left",)), (5, ("back",)),
                  (2.5, ("left",)), (2.5, ("forward",)), (5, ("right",)), (2.5, ("back",)),
                  (2.5, ("left",)), (5, ("forward",)), (2.5, ("left",)), (2.5, ("back",)),
                  (2.5, ("right",))]
        dead = False
        e.start_autoclick()
        try:
            while not dead:
                if self.cfg.get("sprinkler_type") == "Supreme":
                    steps = square
                else:
                    steps = [(0, ())] * 5
                for tiles, dirs in steps:
                    if tiles:
                        e.nm_walk(tiles, *dirs)
                    else:
                        e.wait(1)
                    if self.bars():
                        seen = time.monotonic()
                    elif time.monotonic() - seen > 45:
                        dead = True
                        break
                    # comme Natro : la fenêtre de l'amulette Shell = escargot mort → Keep Old
                    if self.vision_ok() and machines.amulet_prompt(e, None, "Shell"):
                        dead = True
                        break
                if mins and time.monotonic() - start > mins * 60:
                    break
        finally:
            e.stop_autoclick()
            self.rot("rot_down", 2)
        if dead:
            self.keep_amulet("Shell")
            self.killed(name, "stump_snail")
        else:
            e.log(f"{name}: time limit reached, coming back in 30 min.")
            self.retry_in("stump_snail", 1800)

    def coco_crab(self):
        e, name = self.e, "Coconut Crab"
        for attempt in range(2):
            e.reset_character(convert=False)
            e.set_phase(f"{name}: going to Coconut")
            if not e.goto_field("Coconut"):
                return
            e.tap("sprinkler")
            e.nm_move(1400, "right")
            e.nm_move(1000, "back")
            e.set_phase(f"{name}: searching")
            if not self.wait_bars(20, 0.25):
                e.log(f"{name} not found: trying again in 2 h.")
                self.retry_in("coco_crab", 7200)
                return
            e.set_phase(f"{name}: fighting")
            result = self._crab_fight()
            if result == "dead":
                e.set_phase(f"{name}: looting")
                for d in ("right", "left") * 3:
                    self.loot(9, 4, d)
                self.killed(name, "coco_crab")
                return
            if result == "timeout":
                e.log(f"{name}: 15 min limit reached, coming back in 30 min.")
                self.retry_in("coco_crab", 1800)
                return
        e.log(f"[!] {name} not defeated: trying again in 30 min.")
        self.retry_in("coco_crab", 1800)

    def _crab_fight(self):
        """Motif d'esquive de Natro (cycle de 24 s) en cliquant, 15 min maximum."""
        e = self.e
        moves, md, lr_start = 14, 0.31, 0.5
        start = seen = time.monotonic()

        def until(t0, t):
            e.wait(max(0.0, t0 + t - time.monotonic()))

        def status():
            if self.bars():
                nonlocal seen
                seen = time.monotonic()
            if self.text_seen("crab", 70) or time.monotonic() - seen > 8:
                return "dead"
            if time.monotonic() - start > 900:
                return "timeout"
            return None

        e.start_autoclick()
        try:
            while True:
                t0 = time.monotonic()
                e.nm_walk(4, "forward")
                until(t0, lr_start)
                for i in range(2):
                    base = lr_start + i * 2 * md * moves
                    e.nm_walk(1, "forward")
                    for k in range(1, moves + 1):
                        e.nm_walk(2, "left")
                        until(t0, base + k * md)
                        r = status()
                        if r:
                            return r
                    e.nm_walk(1, "back")
                    for k in range(1, moves + 1):
                        e.nm_walk(2, "right")
                        until(t0, base + md * moves + k * md)
                        r = status()
                        if r:
                            return r
                until(t0, 19)
                e.nm_walk(6.5, "back")
                until(t0, 24)
                r = status()
                if r:
                    return r
        finally:
            e.stop_autoclick()

    # ------------------------------------------------------------ Mondo Chick
    def mondo_due(self):
        """Mondo apparaît au début de chaque heure (Natro : minutes 0 à 13, heure UTC)."""
        if self.cfg.get("mondo", "Off") not in ("Buff", "Kill") or not self.e.vision.available():
            return False
        return time.gmtime().tm_min < 14 and time.time() - float(self.cfg.get("mondo_last", 0)) > 960

    def mondo(self):
        e, mode = self.e, self.cfg.get("mondo", "Off")
        self.cfg["mondo_last"] = time.time()
        e.save_cfg()
        e.reset_character(convert=False)
        e.set_phase(f"Mondo Chick ({mode}): going to Mountain Top")
        if not e.goto_field("Mountain Top"):
            return
        e.nm_walk(14, "right")
        self.rot("rot_left")
        bars = self.wait_bars(20, 0.25)
        # Mondo s'abîme tout seul avant qu'on arrive : une barre à 100 % = un planteur
        if not any(b < 100 for b in bars):
            e.log("Mondo Chick not found.")
            return
        e.set_phase(f"Mondo Chick: {'buff' if mode == 'Buff' else 'fighting'}")
        if mode == "Buff":
            e.wait(float(self.cfg.get("mondo_secs", 120)))
            return
        quiet = 0
        for i in range(3600):                  # 15 min max (pas de 0,25 s)
            b = self.bars()
            if not b or b == [100.0]:
                quiet += 1
                if quiet >= 60:               # rien depuis 15 s
                    break
            else:
                quiet = 0
            if i % 4 == 0:
                if time.gmtime().tm_min > 14:
                    e.log("Mondo Chick: the 15 minutes are over.")
                    return
                if self.text_seen("mondo3", 50):
                    break
            if i % 240 == 239:                 # un clic par minute, comme Natro
                e.kb.tap(BTN_LEFT, 0.05)
            e.wait(0.25)
        else:
            return
        self.killed("Mondo Chick")
        loot = self.cfg.get("mondo_loot", "Random")
        if loot == "Ignore":
            return
        right = random.random() < 0.5 if loot == "Random" else loot == "Right"
        tc, afc = ("right", "left") if right else ("left", "right")
        e.set_phase("Mondo Chick: looting")
        self.rot("rot_left")
        e.nm_walk(7.5, "forward", "right")
        e.nm_walk(7.5, tc)
        e.start_autoclick()
        try:
            t0 = time.monotonic()
            for i in range(12):
                if time.monotonic() - t0 > 45:
                    break
                self.loot(16, 5, afc if i % 2 == 0 else tc)
        finally:
            e.stop_autoclick()
