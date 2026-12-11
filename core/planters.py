"""Planteurs, comme les « Manual Planters » de Natro (mp_Planter, mp_PlantPlanter, mp_HarvestPlanter).

Trois emplacements. Chacun a une liste de « cycles » (un planteur + un champ) qu'il enchaîne : quand
le planteur d'un emplacement est récolté, le suivant de sa liste est posé.

Poser : reset à la ruche, trajet « gtp » de Natro jusqu'au champ, inventaire, on cherche le planteur
(image de Natro, sinon son nom lu par tesseract), on le glisse au milieu de l'écran, « Yes », puis
on lit les messages « 3 planteurs déjà posés » / « déjà un planteur ici » / « tu es sur quelque
chose ».

Récolter : trajet jusqu'au champ, on attend le bouton E (sinon on tourne en spirale pour le trouver,
comme nm_searchForE), E, « Yes » si le planteur n'est pas encore plein, puis on ramasse le butin en
faisant des allers-retours (nm_loot).

Planteur introuvable au moment de récolter mais présent dans l'inventaire : il a été ramassé à la
main (« phantom planter » de Natro), on l'oublie.
"""
import json
import os
import time

from . import config as C
from . import natro
from .vision import find, template

PLANTER_FILE = os.path.join(natro.NATRO_DIR, "planters.json")

# nom affiché → identifiant de Natro (images, temps de pousse)
PLANTERS = {
    "Paper": "PaperPlanter", "Ticket": "TicketPlanter", "Plastic": "PlasticPlanter",
    "Candy": "CandyPlanter", "Red Clay": "RedClayPlanter", "Blue Clay": "BlueClayPlanter",
    "Tacky": "TackyPlanter", "Pesticide": "PesticidePlanter", "Heat-Treated": "HeatTreatedPlanter",
    "Hydroponic": "HydroponicPlanter", "Petal": "PetalPlanter", "Plenty": "PlanterOfPlenty",
}
ALIASES = {"Planter of Plenty": "PlanterOfPlenty", "Planter Of Plenty": "PlanterOfPlenty"}
PLANTER_NAMES = list(PLANTERS)
# nom dans l'inventaire du jeu (lu par tesseract si l'image de Natro ne colle pas)
INV_TITLE = {v: ("The Planter Of Plenty" if v == "PlanterOfPlenty" else k + " Planter")
             for k, v in PLANTERS.items()}
INV_IMAGE = {v: ("planterofplenty" if v == "PlanterOfPlenty" else v) for v in PLANTERS.values()}

NECTAR = {"Dandelion": "Comforting", "Bamboo": "Comforting", "Pine Tree": "Comforting",
          "Coconut": "Refreshing", "Strawberry": "Refreshing", "Blue Flower": "Refreshing",
          "Pineapple": "Satisfying", "Sunflower": "Satisfying", "Pumpkin": "Satisfying",
          "Stump": "Motivating", "Spider": "Motivating", "Mushroom": "Motivating", "Rose": "Motivating",
          "Pepper": "Invigorating", "Mountain Top": "Invigorating", "Clover": "Invigorating",
          "Cactus": "Invigorating"}
FIELDS = list(NECTAR)

# comme Natro : chaque cycle est « Full » (récolté plein) ou « Timed » (récolté après l'intervalle)
INTERVALS = ["30 mins", "1 hour", "2 hours", "3 hours", "4 hours", "5 hours", "6 hours"]
_HOURS = {"30 mins": 0.5, "1 hour": 1, "2 hours": 2, "3 hours": 3, "4 hours": 4, "5 hours": 5,
          "6 hours": 6}
MAX_CYCLES = 9
RETRY_S = 30 * 60          # planteur absent, 3 planteurs déjà posés… : on réessaie plus tard

_grow = None


def grow_table():
    """{champ: {planteur: (bonus nectar, bonus vitesse, heures de pousse)}} (tables de Natro)."""
    global _grow
    if _grow is None:
        try:
            with open(PLANTER_FILE, encoding="utf-8") as f:
                raw = json.load(f)
        except (OSError, ValueError):
            raw = {}
        _grow = {field: {p[0]: (p[1], p[2], p[3]) for p in rows} for field, rows in raw.items()}
    return _grow


def grow_hours(field, pid):
    return grow_table().get(field, {}).get(pid, (1, 1, 0))[2]


def pid_of(name):
    return PLANTERS.get(name) or ALIASES.get(name, name)


def name_of(pid):
    return next((k for k, v in PLANTERS.items() if v == pid), pid)


def default_cfg():
    return {"mode": "Off", "harvest_every": "2 hours", "loot": True,
            "slots": [{"cycles": []} for _ in range(3)], "next": [0, 0, 0]}


def migrate(c):
    """Anciens réglages (un seul « harvest » pour tout, interrupteur « enabled ») → ceux de Natro."""
    if "enabled" in c:                    # ancien interrupteur (le défaut « mode » est déjà fusionné)
        c["mode"] = "Manual" if c.pop("enabled") else "Off"
    old = c.pop("harvest", None)
    if old:
        timed = old.startswith("Every")
        if timed:
            h = old.replace("Every ", "")
            c["harvest_every"] = {"30 min": "30 mins", "1 h": "1 hour"}.get(h, h.replace(" h", " hours"))
        for s in c.get("slots", []):
            for cy in s.get("cycles", []):
                cy.setdefault("harvest", "Timed" if timed else "Full")
    for k, v in default_cfg().items():
        c.setdefault(k, v)
    while len(c["slots"]) < 3:
        c["slots"].append({"cycles": []})
    while len(c["next"]) < 3:
        c["next"].append(0)
    return c


def hours_text(h):
    """9.69 → « 9 h 41 »."""
    m = int(round(h * 60))
    return f"{m // 60} h {m % 60:02d}" if m >= 60 else f"{m} min"


def describe(pid, field):
    """« Grows in 9 h 41 · nectar ×1.5 · speed ×1.45 » pour l'interface (tables de Natro)."""
    nb, sb, h = grow_table().get(field, {}).get(pid, (1, 1, 0))
    return f"Grows in {hours_text(h)} · nectar ×{nb:g} · speed ×{sb:g}"


def best_for(field):
    """Planteurs triés du meilleur au moins bon pour ce champ (bonus nectar × vitesse, comme Natro)."""
    t = grow_table().get(field, {})
    return sorted(t, key=lambda p: -(t[p][0] * t[p][1]))


def find_yes(e, f, W, H, ocr=False):
    """Bouton « Yes » de la question au milieu de l'écran : image de Natro (on clique où elle est,
    comme Natro), sinon le mot « Yes » lu par tesseract (le rendu de Sober diffère parfois)."""
    from . import machines, report
    pos = machines.seek(e, "general/yes", W // 2 - 250, H // 2 - 52, 500, 150, 2, f)
    if pos or not ocr or not report.ocr_available():
        return pos
    from PIL import Image
    x0, y0 = max(W // 2 - 300, 0), max(H // 2 - 120, 0)
    crop = e.vision.sub(f, x0, y0, 600, 300).clip(0, 255).astype("uint8")
    for txt, wx, wy, ww, wh in report.ocr_words(Image.fromarray(crop), 11):
        if txt.lower().strip(".!?") == "yes":
            return x0 + wx + ww // 2, y0 + wy + wh // 2
    return None


class Planters:
    def __init__(self, e):
        self.e = e
        self.retry = [0.0, 0.0, 0.0]

    # ------------------------------------------------------------ réglages / état
    @property
    def cfg(self):
        return migrate(self.e.cfg.setdefault("planters", default_cfg()))

    @property
    def state(self):
        st = self.e.cfg.get("planters_state")
        if not isinstance(st, list):
            st = []
        st = (st + [None, None, None])[:3]
        self.e.cfg["planters_state"] = st
        return st

    def _save(self):
        try:
            self.e.save_cfg()
        except Exception:  # noqa: BLE001
            pass

    def _cycles(self, i):
        """Cycles utilisables de l'emplacement i : comme Natro, on s'arrête au premier incomplet."""
        out = []
        for c in self.cfg["slots"][i].get("cycles", [])[:MAX_CYCLES]:
            if pid_of(c.get("planter", "")) not in PLANTERS.values() or c.get("field") not in NECTAR:
                break
            out.append(c)
        return out

    def _ready_at(self, field, pid, now, full=True):
        if not full:
            t = now + _HOURS.get(self.cfg.get("harvest_every"), 2) * 3600
            # comme Natro : on regroupe avec un autre planteur qui est prêt juste avant
            for s in self.state:
                if s and t - 300 < s.get("ready_at", 0) < t:
                    t = s["ready_at"]
            return t
        return now + grow_hours(field, pid) * 3600

    # ------------------------------------------------------------ boucle
    def due(self):
        if self.cfg.get("mode") != "Manual" or not self.e.vision.available():
            return False
        now = time.time()
        for i in range(3):
            st = self.state[i]
            if now < self.retry[i]:
                continue
            if st and now >= st.get("ready_at", 0):
                return True
            if not st and self._cycles(i):
                return True
        return False

    def run(self):
        """mp_Planter : on récolte ce qui est prêt, puis on pose dans les emplacements vides."""
        if not self.due():
            return
        for i in range(3):
            st = self.state[i]
            if st and time.time() >= st.get("ready_at", 0) and time.time() >= self.retry[i]:
                self.harvest(i)
        for i in range(3):
            if not self.state[i] and self._cycles(i) and time.time() >= self.retry[i]:
                self.plant(i)

    # ------------------------------------------------------------ poser
    def _next_cycle(self, i):
        """Prochain cycle de l'emplacement i dont le champ et le planteur sont libres (Natro ne met
        pas deux planteurs dans le même champ, ni deux fois le même planteur)."""
        cycles = self._cycles(i)
        if not cycles:
            return None, None
        used_fields = {s["field"] for s in self.state if s}
        used = {s["planter"] for s in self.state if s}
        start = self.cfg["next"][i] % len(cycles)
        for k in range(len(cycles)):
            n = (start + k) % len(cycles)
            c = cycles[n]
            if c["field"] not in used_fields and pid_of(c["planter"]) not in used:
                return n, c
        return None, None

    def _advance(self, i, n):
        cycles = self._cycles(i)
        if cycles:
            self.cfg["next"][i] = (n + 1) % len(cycles)

    def plant(self, i):
        from . import feed, machines
        e = self.e
        n, c = self._next_cycle(i)
        if c is None:
            return False
        pid, field = pid_of(c["planter"]), c["field"]
        label = f"{name_of(pid)} planter in {field}"
        e.set_shift_lock(False)
        e.reset_character(convert=True)
        e.set_phase(f"Planters: placing {label}")
        e.log(f"Planters: placing the {label}.")
        e.run_script("gtp", natro.path_id(field))
        feed.DISPLAY[INV_IMAGE[pid]] = INV_TITLE[pid]
        start = feed.inventory_search(e, INV_IMAGE[pid])
        if start is None:
            e.log(f"[!] Planters: no {name_of(pid)} planter in your inventory (trying again in 30 min).")
            e.debug_shot("planter_inventory")
            feed.close_menu(e, "itemmenu")
            self.retry[i] = time.time() + RETRY_S
            return False
        yes = None
        for k in range(10):
            f, W, H, oy = machines.geo(e)
            if f is None:
                break
            yes = find_yes(e, f, W, H)
            if yes:
                break
            sy = feed.locate_item(e, f, INV_IMAGE[pid], oy + 150)
            if sy is None:
                break
            feed.drag(e, 30, sy, W // 2, H // 2)            # sur le terrain, au milieu de l'écran
            e.wait(0.4)
        for k in range(25):
            if yes:
                break
            e.wait(0.2)
            f, W, H, oy = machines.geo(e)
            if f is None:
                break
            yes = find_yes(e, f, W, H, ocr=(k % 5 == 4))
        if not yes:
            e.log(f"[!] Planters: the « Plant? » question didn't show up for the {label}.")
            e.debug_shot("planter_place")
            feed.close_menu(e, "itemmenu")
            self.retry[i] = time.time() + RETRY_S
            return False
        machines.click(e, yes[0], yes[1])
        f, W, H, oy = machines.geo(e)
        e.mouse_move(350, oy + 100)
        result = self._place_message()
        feed.close_menu(e, "itemmenu")
        if result == "three":
            e.log("[!] Planters: 3 planters are already placed in the game (take them or let "
                  "Natrux know with « Forget » in the Planters tab). Trying again in 30 min.")
            self.retry[i] = time.time() + RETRY_S
            return False
        if result == "already":
            e.log(f"[!] Planters: there's already a planter in {field}; skipping to the next one.")
            self._advance(i, n)
            self._save()
            return False
        if result == "standing":
            e.log(f"[!] Planters: couldn't place the {label} here (standing on something).")
            self.retry[i] = time.time() + 10 * 60
            return False
        now = time.time()
        full = c.get("harvest", "Full") != "Timed"
        self.state[i] = {"planter": pid, "field": field, "nectar": NECTAR[field], "full": full,
                         "planted_at": now, "ready_at": self._ready_at(field, pid, now, full)}
        self._advance(i, n)
        self._save()
        left = (self.state[i]["ready_at"] - now) / 3600
        e.log(f"Planters: {label} placed, harvest in {left:.1f} h.")
        return True

    def _place_message(self):
        """Message en bas à droite après « Yes » (images de Natro, comme nm_imgSearch « lowright »)."""
        from . import machines
        e = self.e
        for _ in range(10):
            e.wait(0.1)
            f, W, H, oy = machines.geo(e)
            if f is None:
                return None
            area = e.vision.sub(f, W // 2, H // 2, W - W // 2, H - H // 2)
            for name, res in (("files/3planters", "three"), ("files/planteralready", "already"),
                              ("files/standing", "standing")):
                try:
                    if find(area, template("natro/" + name), 30) is not None:
                        return res
                except (KeyError, OSError):
                    continue
        return None

    # ------------------------------------------------------------ récolter
    def _e_visible(self):
        f = self.e.frame()
        return f is not None and self.e.vision.e_prompt(f)

    def search_for_e(self):
        """nm_searchForE : spirale en avançant et en tournant la caméra, jusqu'à voir le E."""
        e = self.e
        fwd = e.key("forward")
        for i in range(1, 9):
            for _ in range(2):
                e.kb.down(fwd)
                try:
                    for _step in range(6 * i):            # 3*i tuiles, par demi-tuiles
                        e.walk_time(0.5)
                        if self._e_visible():
                            break
                finally:
                    e.kb.up(fwd)
                if self._e_visible():
                    e.wait(0.5)                            # pas dépassé ?
                    if self._e_visible():
                        return True
                    e.nm_walk(0.5, "back")
                    if self._e_visible():
                        return True
                e.tap("rot_right")
                e.tap("rot_right")
        return False

    def harvest(self, i):
        from . import feed, machines
        e = self.e
        st = self.state[i]
        pid, field = st["planter"], st["field"]
        label = f"{name_of(pid)} planter in {field}"
        e.set_shift_lock(False)
        e.reset_character(convert=True)
        e.set_phase(f"Planters: harvesting {label}")
        e.log(f"Planters: harvesting the {label}.")
        e.run_script("gtp", natro.path_id(field))
        found = False
        for _ in range(5):
            if self._e_visible():
                found = True
                break
            e.wait(0.2)
        if not found:
            e.set_phase(f"Planters: looking for the {label}")
            found = self.search_for_e()
        if not found:
            # ramassé à la main ? (« phantom planter » de Natro) : il est revenu dans l'inventaire
            feed.DISPLAY[INV_IMAGE[pid]] = INV_TITLE[pid]
            back = feed.inventory_search(e, INV_IMAGE[pid], max_scrolls=40)
            feed.close_menu(e, "itemmenu")
            if back is not None:
                e.log(f"Planters: the {label} is already back in your inventory: forgetting it.")
                self.state[i] = None
                self._save()
            else:
                e.log(f"[!] Planters: couldn't find the {label}; trying again in 30 min.")
                e.debug_shot("planter_harvest")
                self.retry[i] = time.time() + RETRY_S
            return False
        e.tap("interact", 0.1)
        for _ in range(50):
            if not self._e_visible():
                break
            e.wait(0.1)
        e.wait(0.05)
        for k in range(4):                                  # « pas encore plein, récolter ? » → Yes
            f, W, H, oy = machines.geo(e)
            if f is None:
                break
            yes = find_yes(e, f, W, H, ocr=(k == 3))
            if yes:
                no = machines.seek(e, "general/no", W // 2 - 250, H // 2 - 52, 500, 150, 2, f)
                if st.get("full", True) and no:
                    # le jeu demande « récolter quand même ? » : pas encore plein → No, on revient
                    # plus tard (Natro fait pareil en mode « Full »)
                    machines.click(e, no[0], no[1])
                    e.mouse_move(350, oy + 100)
                    st["ready_at"] = time.time() + 20 * 60
                    self._save()
                    e.log(f"Planters: the {label} isn't full yet; back in 20 min.")
                    return False
                machines.click(e, yes[0], yes[1])
                e.mouse_move(350, oy + 100)
                break
            e.wait(0.05)
        self.state[i] = None
        self._save()
        e.stats.planters = getattr(e.stats, "planters", 0) + 1
        e.log(f"Planters: {label} harvested.")
        if self.cfg.get("loot", True):
            e.set_phase(f"Planters: picking up the {name_of(pid)} loot")
            e.wait(1.0)
            speed = max(float(e.cfg.get("move_speed", 28)), 1.0)
            e.nm_move(1500 * round(18 / speed, 2), "back", "right")
            for _ in range(5):                              # nm_loot(9, 5, "left")
                e.nm_walk(9, "forward")
                e.nm_walk(1.5, "left")
                e.nm_walk(9, "back")
                e.nm_walk(1.5, "left")
        return True

    # ------------------------------------------------------------ interface
    def summary(self):
        """Lignes pour l'onglet Planters : (emplacement, texte)."""
        out = []
        now = time.time()
        for i, st in enumerate(self.state):
            if not st:
                out.append((i, "Empty"))
                continue
            left = st.get("ready_at", 0) - now
            when = "ready" if left <= 0 else f"{int(left // 3600)} h {int(left % 3600 // 60):02d}"
            out.append((i, f"{name_of(st['planter'])} in {st['field']} — {when}"))
        return out


def harvest_now(cfg, i):
    st = (cfg.get("planters_state") or [None] * 3)
    if i < len(st) and st[i]:
        st[i]["ready_at"] = 0


def forget(cfg, i):
    st = (cfg.get("planters_state") or [None] * 3)
    if i < len(st):
        st[i] = None
