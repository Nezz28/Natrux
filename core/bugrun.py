"""Bug run de Natro (partie monstres de nm_Bugrun) : araignée, coccinelles, scarabées rhinocéros,
mantes, loup-garou et scorpions, dans le même ordre, avec les mêmes enchaînements à pied d'un
champ à l'autre, les mêmes temps de combat et le même ramassage des tokens. Les monstres sont
repérés à leur barre de vie (nm_HealthDetection). Les boss sont dans core/bosses.py."""
import time

from .inputs import BTN_LEFT
from .vision import health_bars

# (id, nom, réapparition en s) — comme Natro
MOBS = [
    ("ladybugs", "Ladybugs", 330),
    ("rhinos", "Rhino Beetles", 330),
    ("spider", "Spider", 1830),
    ("mantis", "Mantis", 1230),
    ("scorpions", "Scorpions", 1230),
    ("werewolf", "Werewolf", 3630),
]
QUEST_NAMES = {"Ladybugs": "ladybugs", "RhinoBeetles": "rhinos", "Spider": "spider", "Mantis": "mantis",
               "Scorpions": "scorpions", "Werewolf": "werewolf"}


class BugRun:
    def __init__(self, e):
        self.e = e

    # ------------------------------------------------------------ réglages
    @property
    def cfg(self):
        return self.e.cfg

    def st(self, mob):
        return self.cfg.setdefault("bugrun", {}).setdefault(mob, {"enabled": False, "loot": True, "last": 0})

    def wanted(self, mob):
        return self.st(mob).get("enabled") or mob in getattr(self.e, "quest_mobs", set())

    def due(self, mob):
        respawn = dict((m, r) for m, _, r in MOBS)[mob]
        respawn *= 1 - float(self.cfg.get("monster_respawn", 0)) * 0.01
        return self.wanted(mob) and time.time() - self.st(mob).get("last", 0) > respawn

    def done(self, mob, kills=1):
        self.st(mob)["last"] = time.time()
        getattr(self.e, "quest_mobs", set()).discard(mob)
        self.cfg["bug_kills"] = int(self.cfg.get("bug_kills", 0)) + kills
        self.e.stats.bug_kills = getattr(self.e.stats, "bug_kills", 0) + kills
        self.e.save_cfg()

    def loot_on(self, mob):
        return self.st(mob).get("loot", True)

    @property
    def bees(self):
        return int(self.cfg.get("hive_bees", 50))

    def mf(self):
        return round(18 / max(float(self.cfg["move_speed"]), 1.0), 2)

    # ------------------------------------------------------------ gestes
    def w(self, tiles, *dirs):
        self.e.nm_walk(tiles, *dirs)

    def move(self, ms, *dirs):
        self.e.nm_move(ms * self.mf(), *dirs)

    def rot(self, action, n=1):
        for _ in range(n):
            self.e.tap(action)

    def tool(self, on):
        if on and self.cfg.get("tool_mode") == "Off":
            return
        (self.e.kb.down if on else self.e.kb.up)(BTN_LEFT)

    def bars(self):
        f = self.e.frame()
        return health_bars(f) if f is not None else []

    def found(self, tries=20, gap=0.15):
        for _ in range(tries):
            if self.bars():
                return True
            self.e.wait(gap)
        return False

    def nm_loot(self, length, reps, direction):
        for _ in range(reps):
            self.w(length, "forward")
            self.w(1.5, direction)
            self.w(length, "back")
            self.w(1.5, direction)

    def go(self, field, label, wait):
        self.e.reset_character(convert=True)
        self.e.wait(min(wait, max((50 - self.bees), 0)))
        self.e.set_phase(f"Bug run: {label}")
        self.e.goto_field(field)

    def fight(self, outer, inner, rot_at=None, gap=0.1, zoom=True, rot_down_extra=True):
        """La boucle « wait to kill » de Natro : True quand plus aucune barre de vie n'est visible."""
        self.rot("rot_up", 4)
        self.tool(True)
        r = False
        try:
            for o in range(outer):
                killed = False
                for i in range(1, inner + 1):
                    if self.bars():
                        break                      # encore en vie : on continue de taper
                    if rot_at and i == rot_at:
                        self.rot("rot_left", 2)
                        r = True
                    self.e.wait(gap)
                    if zoom:
                        self.e.tap("zoom_out")
                    if i == inner:
                        killed = True
                if killed:
                    break
            self.rot("rot_down", 4)
            if r and rot_down_extra:
                self.rot("rot_right", 2)
            self.e.wait(0.5)
        finally:
            self.tool(False)
        return True                                 # comme Natro : fini (tué ou temps écoulé)

    def fight_moving(self, rounds, order):
        """Loup-garou / scorpions : on tourne en carré en vérifiant les barres de vie. Renvoie le
        dernier tour (pour le ramassage)."""
        i = 0
        self.tool(True)
        try:
            for i in range(1, rounds + 1):
                self.move(1500, order[(i - 1) % 4])
                dead = False
                for k in range(1, 6):
                    if self.bars():
                        break
                    self.e.tap("zoom_out")
                    if k == 5:
                        dead = True
                        break
                    self.e.wait(0.25)
                if dead:
                    break
            self.rot("rot_down", 4)
            self.e.wait(0.5)
        finally:
            self.tool(False)
        return i

    # ------------------------------------------------------------ le bug run
    def run(self):
        if not any(self.due(m) for m, _, _ in MOBS):
            return
        e = self.e
        e.set_shift_lock(False)
        bypass = False

        # --- araignée
        if self.due("spider") and self.bees >= 5:
            for attempt in range(2):
                self.go("Spider", "Spider", 20)
                if self.found() and self.fight(30, 20, rot_at=10):
                    break
            self.done("spider")
            if self.loot_on("spider"):
                e.set_phase("Bug run: looting Spider")
                self.tool(True)
                self.w(3, "right")
                for _ in range(3):
                    self.w(9, "forward"), self.w(1.5, "left"), self.w(9, "back"), self.w(1.5, "left")
                self.w(6, "back")
                self.tool(False)
            if self.due("ladybugs"):
                bypass = True
                e.set_phase("Bug run: Ladybugs (Strawberry)")
                if not self.loot_on("spider"):
                    self.w(4.5, "back"), self.w(4.5, "left")
                self.w(30, "left")
                self.rot("rot_left", 2)

        # --- coccinelles : fraise puis champignon
        if self.due("ladybugs"):
            if self.bees >= 5:
                for attempt in range(2):
                    if not bypass:
                        self.go("Strawberry", "Ladybugs (Strawberry)", 5)
                        e.wait(1)
                    bypass = False
                    if self.found() and self.fight(10, 10, rot_at=5):
                        break
                self.done("ladybugs", 2)
                if self.loot_on("ladybugs"):
                    self.tool(True)
                    self.w(2, "back"), self.w(8, "right", "back")
                    for _ in range(2):
                        self.w(14, "forward"), self.w(1.5, "left"), self.w(14, "back"), self.w(1.5, "left")
                    self.w(14, "forward")
                    self.tool(False)
                e.set_phase("Bug run: Ladybugs (Mushroom)")
                self.w(12, "left"), self.w(16, "back"), self.w(16, "back", "left")
                bypass = True
            for attempt in range(2):
                if not bypass:
                    self.go("Mushroom", "Ladybugs (Mushroom)", 5)
                    self.rot("rot_left", 2)
                bypass = False
                if self.found() and self.fight(10, 20, rot_at=10):
                    break
            if self.loot_on("ladybugs"):
                self.tool(True)
                self.w(5, "right", "back"), self.w(2, "right")
                self.nm_loot(9, 4, "left")
                self.tool(False)

        if e.bosses.mondo_due():
            e.bosses.mondo()

        # --- trèfle : coccinelles et / ou rhinos
        field = None
        if self.due("ladybugs") or self.due("rhinos"):
            for attempt in range(2):
                self.go("Clover", "Ladybugs / Rhino Beetles (Clover)", 10)
                if self.found() and self.fight(10, 10, gap=0.25, zoom=False):
                    break
            field = "clover"
            if self.wanted("ladybugs"):
                self.done("ladybugs")
            if (self.wanted("ladybugs") and self.loot_on("ladybugs")) or (self.wanted("rhinos") and self.loot_on("rhinos")):
                self.tool(True)
                self.w(4, "right"), self.w(8, "forward"), self.w(1.5, "left"), self.w(8, "back")
                self.w(1.5, "left"), self.w(8, "forward"), self.w(1.5, "left"), self.w(16, "back")
                for _ in range(2):
                    self.w(1.5, "left"), self.w(8, "forward"), self.w(1.5, "left"), self.w(8, "back")
                self.tool(False)

        # --- rhinos : fleur bleue, puis bambou
        if self.due("rhinos"):
            if field == "clover":
                e.wait(5)
                e.set_phase("Bug run: Rhino Beetles (Blue Flower)")
                self.w(22, "back")
                self.rot("rot_left", 2)
                self.w(10, "back")
            else:
                self.go("Blue Flower", "Rhino Beetles (Blue Flower)", 5)
            if self.found():
                self.fight(12, 20, rot_at=10)
            if self.bees < 5:
                self.done("rhinos")
                if self.loot_on("rhinos"):
                    self.tool(True)
                    self.w(2, "back"), self.w(5, "right", "back")
                    self.nm_loot(8, 3, "left")
                    self.tool(False)
            else:
                for attempt in range(2):
                    self.go("Bamboo", "Rhino Beetles (Bamboo)", 10)
                    if self.found() and self.fight(15, 20, rot_at=10):
                        break
                field = "bamboo"
                if self.bees < 10:
                    self.done("rhinos")
                    if self.loot_on("rhinos"):
                        self.tool(True)
                        self.w(9, "back"), self.w(1.5, "right")
                        for _ in range(2):
                            self.w(18, "forward"), self.w(1.5, "left"), self.w(18, "back"), self.w(1.5, "left")
                        self.w(18, "forward")
                        self.tool(False)

        # --- ananas : rhinos et / ou mantes (10 abeilles et plus)
        if (self.due("mantis") or self.due("rhinos")) and self.bees >= 10:
            walk = field == "bamboo" and self.due("rhinos") and \
                str(e.natro_vars()["MoveMethod"]).lower() == "walk"
            if walk:
                e.set_phase("Bug run: Pineapple")
                if self.loot_on("rhinos"):
                    self.move(1000, "forward", "right"), self.move(8500, "forward")
                    self.move(2500, "left"), self.move(5500, "right")
                else:
                    self.move(8000, "forward"), self.move(4000, "right")
                e.kb.down(e.key("forward"))
                e.wait(0.2)
                e.tap("jump", 0.1)
                e.wait(0.8)
                e.kb.up(e.key("forward"))
                self.rot("rot_left", 2)
                self.move(14000, "forward")
            for attempt in range(2):
                if not walk:
                    self.go("Pineapple", "Rhino Beetles / Mantis (Pineapple)", 20)
                walk = False
                if self.found() and self.fight(20, 20, rot_at=10):
                    break
            if self.wanted("rhinos"):
                self.done("rhinos")
            if self.wanted("mantis") and self.bees < 15:
                self.done("mantis")
            if (self.wanted("mantis") and self.loot_on("mantis")) or (self.wanted("rhinos") and self.loot_on("rhinos")):
                self.tool(True)
                self.move(1000, "back", "right")
                self.nm_loot(13.5, 5, "left")
                self.tool(False)

        if self.bees < 15:
            return
        if e.bosses.mondo_due():
            e.bosses.mondo()

        # --- loup-garou : citrouille
        werewolf = False
        if self.due("werewolf"):
            i = 0
            for attempt in range(2):
                self.go("Pumpkin", "Werewolf (Pumpkin)", 20)
                if self.found():
                    self.rot("rot_up", 4)
                    i = self.fight_moving(25, ["forward", "left", "back", "right"])
                    break
            self.done("werewolf")
            werewolf = True
            if self.loot_on("werewolf"):
                self.tool(True)
                self.w(4.5, "back" if i % 4 in (1, 2) else "forward")
                self.w(4.5, "left" if i % 4 in (0, 1) else "right")
                self.w(4, "back"), self.w(6, "back", "left")
                for _ in range(4):
                    self.w(14, "forward"), self.w(1.5, "right"), self.w(14, "back"), self.w(1.5, "right")
                self.w(14, "forward")
                self.tool(False)

        # --- mantes : pin
        mantis = False
        if self.due("mantis"):
            if werewolf:
                e.set_phase("Bug run: Mantis (Pine Tree)")
                self.move(1500, "forward", "left")
                self.move(6000, "left")
            for attempt in range(2):
                if not werewolf:
                    self.go("Pine Tree", "Mantis (Pine Tree)", 20)
                werewolf = False
                e.wait(0.2)
                if self.found() and self.fight(20, 10, rot_at=5):
                    break
            self.done("mantis")
            mantis = True
            if self.loot_on("mantis"):
                self.tool(True)
                self.w(10, "back"), self.w(1.5, "left")
                for _ in range(3):
                    self.w(10, "forward"), self.w(1.5, "left"), self.w(10, "back"), self.w(1.5, "left")
                self.w(20, "forward"), self.w(1.5, "right"), self.w(10, "back")
                for _ in range(3):
                    self.w(1.5, "right"), self.w(10, "forward"), self.w(1.5, "right"), self.w(10, "back")
                self.tool(False)

        # --- scorpions : rose
        if self.due("scorpions"):
            walk = mantis and str(e.natro_vars()["MoveMethod"]).lower() == "walk"
            if walk:
                e.set_phase("Bug run: Scorpions (Rose)")
                self.rot("rot_left", 4)
                self.move(4000, "right"), self.move(2000, "left"), self.move(17500, "forward")
                self.rot("rot_right", 2)
            i = 0
            for attempt in range(2):
                if not walk:
                    self.go("Rose", "Scorpions (Rose)", 20)
                    self.move(1000, "back"), self.move(1500, "right")
                walk = False
                if self.found():
                    self.rot("rot_up", 4)
                    self.rot("rot_left", 4)
                    i = self.fight_moving(17, ["back", "right", "forward", "left"])
                    break
            self.done("scorpions")
            if self.loot_on("scorpions"):
                self.tool(True)
                self.w(4.5, "forward" if i % 4 in (1, 2) else "back")
                self.w(4.5, "right" if i % 4 in (0, 1) else "left")
                self.w(2, "forward"), self.w(10, "forward", "left")
                for _ in range(4):
                    self.w(16, "back"), self.w(1.5, "right"), self.w(16, "forward"), self.w(1.5, "right")
                self.w(16, "back"), self.w(6, "forward", "left")
                self.tool(False)
