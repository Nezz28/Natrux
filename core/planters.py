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
import re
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
MAX_MISSES = 4                # cherché 4 fois de suite sans le voir : il n'est plus là
# texte du bouton E des personnages, boutiques et machines près des champs
NOT_PLANTER = re.compile(r"talk|speak|shop|bear|egg|\bbuy|purchase|cannon|make honey|view hive|donat")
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
    if pos and machines.is_loss(e, f, pos):
        machines.close_question(e)
        return None
    if pos or not ocr or not report.ocr_available():
        return pos
    from PIL import Image
    x0, y0 = max(W // 2 - 300, 0), max(H // 2 - 120, 0)
    crop = e.vision.sub(f, x0, y0, 600, 300).clip(0, 255).astype("uint8")
    for txt, wx, wy, ww, wh in report.ocr_words(Image.fromarray(crop), 11):
        if txt.lower().strip(".!?") == "yes":
            pos = x0 + wx + ww // 2, y0 + wy + wh // 2
            return None if machines.is_loss(e, f, pos) else pos
    return None


def find_no(e, f, W, H, yes):
    """Bouton « No » à côté de « Yes » : image de Natro, sinon lu par tesseract, sinon en miroir (les
    deux boutons sont de part et d'autre du milieu de l'écran)."""
    from . import machines, report
    pos = machines.seek(e, "general/no", W // 2 - 250, H // 2 - 52, 500, 150, 10, f)
    if pos:
        return pos
    if report.ocr_available():
        from PIL import Image
        x0, y0 = max(W // 2 - 300, 0), max(yes[1] - 40, 0)
        crop = e.vision.sub(f, x0, y0, 600, 80).clip(0, 255).astype("uint8")
        for txt, wx, wy, ww, wh in report.ocr_words(Image.fromarray(crop), 11):
            if txt.lower().strip(".!?") == "no":
                return x0 + wx + ww // 2, y0 + wy + wh // 2
    return W - yes[0], yes[1]


class Planters:
    def __init__(self, e):
        self.e = e
        self.retry = [0.0, 0.0, 0.0]
        self._not_planter, self._e_text = [], None    # boutons E déjà écartés pendant la recherche
        self.missing = {}                     # planteur introuvable → heure du prochain essai
        self.plus = PlantersPlus(self)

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
        mode = self.cfg.get("mode")
        if mode not in ("Manual", "Planters+") or not self.e.vision.available():
            return False
        if mode == "Planters+":
            return self.plus.due()
        now = time.time()
        for i in range(3):
            if self.ready(i):
                return True
            if not self.state[i] and now >= self.retry[i] and self._next_cycle(i)[1] is not None:
                return True
        return False

    def ready(self, i):
        """Le planteur de l'emplacement i est-il à récolter maintenant ?"""
        st, now = self.state[i], time.time()
        if not st or now < st.get("ready_at", 0):
            return False
        return now >= self.retry[i] or bool(st.get("now"))       # « Harvest now » passe avant l'attente

    def run(self):
        """mp_Planter / ba_planter : on récolte ce qui est prêt, puis on pose dans les places vides."""
        left = [s for s in self.state if s and time.time() >= s.get("ready_at", 0)]
        if left and self.cfg.get("mode") not in ("Manual", "Planters+"):
            self.e.warn_once("planters_off", (
                f"{len(left)} planter(s) ready ({', '.join(s['field'] for s in left)}), but Planters is "
                "Off: nothing will be harvested. Turn on Manual or Planters+ in Boost → Planters."))
        if not self.due():
            return
        if self.cfg.get("mode") == "Planters+":
            self.plus.run()
            return
        for i in range(3):
            if self.ready(i):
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
            pid = pid_of(c["planter"])
            if c["field"] not in used_fields and pid not in used and not self.is_missing(pid):
                return n, c
        return None, None

    def _advance(self, i, n):
        cycles = self._cycles(i)
        if cycles:
            self.cfg["next"][i] = (n + 1) % len(cycles)

    def place(self, pid, field, at_field=False):
        """ba_placePlanter / mp_PlantPlanter : va au champ (sauf at_field), prend le planteur dans
        l'inventaire et le pose. Codes de Natro : 1 posé, 2 déjà un planteur dans ce champ,
        3 trois planteurs déjà posés, 4 pas posable ici, 0 planteur introuvable / pas de « Yes »."""
        from . import feed, machines
        e = self.e
        label = f"{name_of(pid)} planter in {field}"
        self.arrived = at_field
        if not at_field:
            # dans le sac ? On regarde avant d'y aller, pour ne pas traverser la carte pour rien
            e.set_phase(f"Planters: looking for the {name_of(pid)} planter")
            if not self._in_inventory(pid):
                return self._not_found(pid)
            e.set_shift_lock(False)
            e.reset_character(convert=True)
            e.set_phase(f"Planters: placing {label}")
            e.log(f"Planters: placing the {label}.")
            e.run_script("gtp", natro.path_id(field))
            self.arrived = True
        start = self._search(pid)
        if start is None:
            feed.close_menu(e, "itemmenu")
            return self._not_found(pid)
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
            return 0
        result = None
        for _ in range(3):                      # question encore là : le clic n'a pas compté
            machines.click(e, yes[0], yes[1])
            f, W, H, oy = machines.geo(e)
            e.mouse_move(350, oy + 100)
            result = self._place_message()
            f, W, H, oy = machines.geo(e)
            yes = None if result or f is None else find_yes(e, f, W, H)
            if not yes:
                break
        if yes:
            e.log(f"[!] Planters: couldn't answer « Yes » for the {label}.")
            feed.close_menu(e, "itemmenu")
            return 0
        feed.close_menu(e, "itemmenu")
        if result == "three":
            e.log("[!] Planters: 3 planters are already placed in the game (take them or use "
                  "« Forget » in the Planters tab).")
            return 3
        if result == "already":
            e.log(f"[!] Planters: there's already a planter in {field}.")
            return 2
        if result == "standing":
            e.log(f"[!] Planters: couldn't place the {label} here (standing on something).")
            return 4
        return 1

    def _not_found(self, pid):
        self.missing[pid] = time.time() + RETRY_S
        self.e.log(f"[!] Planters: no {name_of(pid)} planter in your inventory: skipping it for 30 min.")
        return 0

    def plant(self, i):
        """mp_PlantPlanter : pose le prochain cycle de la ligne i (mode Manual)."""
        e = self.e
        n, c = self._next_cycle(i)
        if c is None:
            return False
        pid, field = pid_of(c["planter"]), c["field"]
        res = self.place(pid, field)
        if res == 0:                                        # introuvable ou pas posé : au suivant
            if not self.is_missing(pid):
                self.missing[pid] = time.time() + 10 * 60
            if self._next_cycle(i)[1] is not None:
                return self.plant(i)
            return False
        if res == 3:
            self.retry[i] = time.time() + RETRY_S
            return False
        if res == 2:
            e.log("Planters: skipping to the next cycle.")
            self._advance(i, n)
            self._save()
            return False
        if res == 4:
            self.retry[i] = time.time() + 10 * 60
            return False
        now = time.time()
        full = c.get("harvest", "Full") != "Timed"
        self.state[i] = {"planter": pid, "field": field, "nectar": NECTAR[field], "full": full,
                         "planted_at": now, "ready_at": self._ready_at(field, pid, now, full)}
        self._advance(i, n)
        self._save()
        left = (self.state[i]["ready_at"] - now) / 3600
        e.log(f"Planters: {name_of(pid)} planter in {field} placed, harvest in {left:.1f} h.")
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
        """Un bouton E qui peut être celui du planteur. Celui d'un personnage ou d'une boutique est ignoré :
        en cherchant un planteur disparu, on parlait à Bee Bear et on ouvrait la boutique d'œufs."""
        f = self.e.frame()
        if f is None or not self.e.vision.e_prompt(f):
            return False
        label = self.e.vision.e_label(f)
        for old in self._not_planter:                       # déjà lu : on ne le relit pas à chaque pas
            if (label is not None and label.shape == old.shape
                    and (label & old).sum() > 0.8 * max((label | old).sum(), 1)):
                return False
        text = self.e.vision.e_text(f)
        if text != self._e_text:
            self._e_text = text
            self.e.dlog(f"Planters: E button seen, it says “{text}”")
        if re.search(r"planter|harvest", text) or not NOT_PLANTER.search(text):
            return True
        if label is not None:
            self._not_planter.append(label)
        self.e.log(f"Planters: that E button isn't a planter (“{text}”), still looking.")
        return False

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
                    for _back in range(9):                 # dépassé ? on recule (comme Natro)
                        e.wait(0.5)
                        if self._e_visible():
                            return True
                        e.nm_walk(1.5, "back")
                for _turn in range(2):
                    e.tap("rot_right")
                    e.wait(0.15)                           # sinon Sober rate la 2e rotation
        return False

    def _e_gone(self, seconds, steady=1):
        """Le bouton E a-t-il disparu ? (`steady` images de suite, en `seconds` au plus)"""
        n = 0
        for _ in range(int(seconds * 10)):
            f = self.e.frame()
            if f is not None:
                n = 0 if self.e.vision.e_prompt(f) else n + 1
                if n >= steady:
                    return True
            self.e.wait(0.1)
        return False

    def _search(self, pid):
        from . import feed
        feed.DISPLAY[INV_IMAGE[pid]] = INV_TITLE[pid]
        return feed.inventory_search(self.e, INV_IMAGE[pid], group=INV_IMAGE.values(), word="planter")

    def is_missing(self, pid):
        return time.time() < self.missing.get(pid, 0)

    def _in_inventory(self, pid):
        from . import feed
        back = self._search(pid)
        if back is None:
            self.e.debug_shot("planter_inventory")          # avant de fermer, pour voir la liste
        feed.close_menu(self.e, "itemmenu")
        return back is not None

    def _later(self, i, seconds):
        self.retry[i] = time.time() + seconds
        if self.state[i] and self.state[i].pop("now", None):
            self._save()

    def harvest(self, i):
        from . import machines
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
        self._not_planter, self._e_text = [], None
        for _ in range(5):
            if self._e_visible():
                found = True
                break
            e.wait(0.2)
        if not found:
            e.set_phase(f"Planters: looking for the {label}")
            found = self.search_for_e()
        pressed = False
        if found:
            for _ in range(3):                              # E appuyé : le bouton doit disparaître
                e.tap("interact", 0.1)
                pressed = self._e_gone(1.5)
                e.wait(0.5)
                if e.leave_talk():                          # c'était un personnage ou une boutique
                    e.log("Planters: that was not the planter.")
                    found = False
                    break
                pressed = pressed or self._e_gone(3)
                if pressed:
                    break
        if not found:
            # ramassé à la main ? (« phantom planter » de Natro) : il est revenu dans l'inventaire
            if self._in_inventory(pid):
                e.log(f"Planters: the {label} is already back in your inventory: forgetting it.")
                self.state[i] = None
                self._save()
            elif st.get("misses", 0) + 1 >= MAX_MISSES:
                e.log(f"[!] Planters: couldn't find the {label} {MAX_MISSES} times in a row: it must be gone, "
                      "forgetting it.")
                e.debug_shot("planter_harvest")
                self.state[i] = None
                self._save()
            else:
                st["misses"] = st.get("misses", 0) + 1
                self._save()
                e.log(f"[!] Planters: couldn't find the {label}; trying again in 30 min.")
                e.debug_shot("planter_harvest")
                self._later(i, RETRY_S)
            return False
        if not pressed and not self._in_inventory(pid):
            e.log(f"[!] Planters: pressing E on the {label} did nothing; trying again in 10 min.")
            e.debug_shot("planter_harvest")
            self._later(i, 10 * 60)
            return False
        # « pas encore plein, récolter ? » : la question met un moment à s'afficher sous Sober
        answered, yes = False, None
        for k in range(25):
            f, W, H, oy = machines.geo(e)
            if f is None:
                break
            yes = find_yes(e, f, W, H, ocr=k in (8, 24))
            if yes is None:
                if answered:
                    break
                e.wait(0.1)
                continue
            answered = True
            if st.get("full", True):
                # pas encore plein → No, on revient plus tard (Natro fait pareil en mode « Full »)
                no = find_no(e, f, W, H, yes)
                machines.click(e, no[0], no[1])
                e.mouse_move(350, oy + 100)
                st["ready_at"] = time.time() + 20 * 60
                self._save()
                e.log(f"Planters: the {label} isn't full yet; back in 20 min.")
                return False
            machines.click(e, yes[0], yes[1])
            e.mouse_move(350, oy + 100)
            e.wait(0.4)
        # vraiment récolté ? Le bouton E part avec le planteur. S'il est encore là, c'est
        # l'inventaire qui tranche (un autre objet à côté peut avoir son propre E).
        gone = self._e_gone(2, steady=3)
        f, W, H, oy = machines.geo(e)
        if f is not None:                                   # question arrivée très tard : elle cache le E
            yes = find_yes(e, f, W, H)
        if (yes or not gone) and not self._in_inventory(pid):
            e.log(f"[!] Planters: the {label} is still there; trying again in 10 min.")
            e.debug_shot("planter_harvest")
            self._later(i, 10 * 60)
            return False
        self.state[i] = None
        self.missing.pop(pid, None)                         # il est revenu dans le sac
        self.retry[i] = 0.0                                 # la place est libre : on peut replanter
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
        # demandé par le joueur : même pas encore plein, et sans attendre le prochain essai
        st[i].update(ready_at=0, full=False, now=True, misses=0)


def forget(cfg, i):
    st = (cfg.get("planters_state") or [None] * 3)
    if i < len(st):
        st[i] = None


# ================================================================ Planters+ (automatique)
# Port de ba_planter de Natro : 5 nectars par ordre de priorité, chacun avec un % minimum ;
# Natrux lit tes nectars sur leurs icônes, pose d'abord pour ceux sous leur minimum (étape 1),
# puis remplit le plus bas (étape 2). Champ : on tourne entre les champs autorisés de ce nectar ;
# planteur : le meilleur autorisé pour ce champ (ordre des tables de Natro).
NECTARS = ["Comforting", "Refreshing", "Satisfying", "Motivating", "Invigorating"]
NECTAR_FIELDS = {"Comforting": ["Dandelion", "Bamboo", "Pine Tree"],
                 "Refreshing": ["Coconut", "Strawberry", "Blue Flower"],
                 "Satisfying": ["Pineapple", "Sunflower", "Pumpkin"],
                 "Motivating": ["Stump", "Spider", "Mushroom", "Rose"],
                 "Invigorating": ["Pepper", "Mountain Top", "Clover", "Cactus"]}
NECTAR_SHORT = {"Comforting": "COM", "Refreshing": "REF", "Satisfying": "SAT", "Motivating": "MOT",
                "Invigorating": "INV"}
# couleur du fond des icônes de nectar (ba_GetNectarPercent de Natro)
NECTAR_COLORS = {"Comforting": (0x7E, 0x9E, 0xB3), "Motivating": (0x93, 0x7D, 0xB3),
                 "Satisfying": (0xB3, 0x98, 0xA7), "Refreshing": (0x78, 0xB3, 0x75),
                 "Invigorating": (0xB3, 0x59, 0x51)}
PLANTER_ORDER = ["PlasticPlanter", "CandyPlanter", "BlueClayPlanter", "RedClayPlanter", "TackyPlanter",
                 "PesticidePlanter", "HeatTreatedPlanter", "HydroponicPlanter", "PetalPlanter",
                 "PlanterOfPlenty", "PaperPlanter", "TicketPlanter"]
# zones de bees (comme les colonnes « Allowed Fields » de Natro)
FIELD_ZONES = [("Starting zone", ["Dandelion", "Sunflower", "Mushroom", "Blue Flower", "Clover"]),
               ("5 bee zone", ["Spider", "Strawberry", "Bamboo"]),
               ("10 bee zone", ["Pineapple", "Stump"]),
               ("15 bee zone", ["Cactus", "Pumpkin", "Pine Tree", "Rose"]),
               ("25 bee zone", ["Mountain Top"]),
               ("35 bee zone", ["Coconut", "Pepper"])]
_ON_PLANTERS = {"PlasticPlanter", "CandyPlanter", "BlueClayPlanter", "RedClayPlanter", "TackyPlanter",
                "PesticidePlanter"}
_ON_FIELDS = {"Blue Flower", "Cactus", "Clover", "Dandelion", "Pepper", "Pine Tree", "Pineapple", "Rose",
              "Spider", "Strawberry", "Sunflower"}
PRESETS = {
    "Blue": (["Comforting", "Motivating", "Satisfying", "Refreshing", "Invigorating"],
             {"Dandelion", "Pine Tree", "Spider", "Rose", "Sunflower", "Pineapple", "Blue Flower",
              "Strawberry", "Clover", "Cactus", "Pepper"}),
    "Red": (["Invigorating", "Refreshing", "Motivating", "Satisfying", "Comforting"],
            {"Cactus", "Pepper", "Blue Flower", "Strawberry", "Spider", "Rose", "Sunflower", "Pineapple",
             "Pumpkin", "Dandelion", "Bamboo", "Pine Tree"}),
    "White": (["Satisfying", "Motivating", "Refreshing", "Comforting", "Invigorating"],
              {"Sunflower", "Pineapple", "Spider", "Rose", "Blue Flower", "Strawberry", "Dandelion",
               "Bamboo", "Pine Tree", "Clover", "Cactus", "Pepper"}),
}
PRESET_NAMES = ["Custom", "Blue", "Red", "White"]
PLUS_HARVEST = ["Every", "Auto", "Full grown"]


def plus_default():
    return {"preset": "Blue", "priority": list(PRESETS["Blue"][0]), "min": [70, 80, 80, 80, 40],
            "harvest": "Every", "interval": 2, "max": 3,
            "planters": {p: p in _ON_PLANTERS for p in PLANTER_ORDER},
            "fields": {f: f in _ON_FIELDS for f in FIELDS}, "last_field": {}}


def plus_cfg(pc):
    c = pc.setdefault("plus", plus_default())
    d = plus_default()
    for k, v in d.items():
        c.setdefault(k, v)
    for k in ("planters", "fields"):
        for kk, vv in d[k].items():
            c[k].setdefault(kk, vv)
    c["priority"] = (list(c["priority"]) + ["None"] * 5)[:5]
    c["min"] = (list(c["min"]) + [80] * 5)[:5]
    return c


def apply_preset(c, name):
    """Préréglages Blue / Red / White de Natro (nm_NectarPreset)."""
    c["preset"] = name
    if name not in PRESETS:
        return
    order, fields = PRESETS[name]
    c["priority"] = list(order)
    c["min"] = [70, 80, 80, 80, 40]
    for f in FIELDS:
        c["fields"][f] = f in fields


def nectar_percent(f, oy, nectar, tol=8):
    """ba_GetNectarPercent : premier pixel de la couleur du nectar dans la barre des buffs, puis
    hauteur de cette couleur en dessous (38 px = 100 %). 0 si l'icône n'est pas là."""
    import numpy as np
    if f is None:
        return 0
    a = np.asarray(f)[..., :3].astype(np.int16)
    y0 = max(int(oy) + 30, 0)
    area = a[y0:y0 + 120, :860]
    col = np.array(NECTAR_COLORS[nectar], np.int16)
    mask = (np.abs(area - col) <= tol).all(axis=2)
    if not mask.any():
        return 0
    ys, xs = np.nonzero(mask)
    k = int(np.lexsort((xs, ys))[0])                     # comme PixelSearch : ligne puis colonne
    y, x = int(ys[k]), int(xs[k])
    px = 1
    for _ in range(38):
        if y + px < mask.shape[0] and mask[y + px, x]:
            px += 1
        else:
            break
    pct = round(px / 38 * 100)
    return 99.99 if pct >= 100 else pct


class PlantersPlus:
    """ba_planter de Natro, sur les mêmes emplacements et la même pose/récolte que le mode Manual."""

    def __init__(self, owner):
        self.o = owner
        self.e = owner.e
        self._pct_cache = (0.0, {})

    @property
    def c(self):
        return plus_cfg(self.o.cfg)

    # ------------------------------------------------------------ lecture des nectars
    def percents(self, fresh=False):
        t, cache = self._pct_cache
        if not fresh and time.time() - t < 20:
            return cache
        e = self.e
        out = {n: 0 for n in NECTARS}
        f = e.frame()
        if f is not None:
            oy = e.vision.oy(f)
            for n in NECTARS:
                out[n] = nectar_percent(f, oy, n)
            if not any(out.values()):
                # repli : la lecture des icônes du Stat Monitor (core/buffbar.py)
                try:
                    from . import buffbar
                    sv = buffbar.detect(f, oy)
                    for n in NECTARS:
                        out[n] = sv.get(n.lower(), 0) or 0
                except Exception:  # noqa: BLE001
                    pass
        self._pct_cache = (time.time(), out)
        return out

    def est(self, nectar):
        return sum(s.get("est_percent", 0) for s in self.o.state if s and s.get("nectar") == nectar)

    # ------------------------------------------------------------ choix (ba_getLastField / NextPlanter)
    def next_field(self, nectar):
        c = self.c
        used = {s["field"] for s in self.o.state if s}
        avail = [f for f in NECTAR_FIELDS[nectar] if c["fields"].get(f) and f not in used]
        if not avail:
            return None
        last = c["last_field"].get(nectar, "")
        if last in avail:
            return avail[(avail.index(last) + 1) % len(avail)]
        return avail[1] if len(avail) > 1 else avail[0]

    def next_planter(self, field):
        c = self.c
        placed = {s["planter"] for s in self.o.state if s}
        for pid in grow_table().get(field, {}):                 # du meilleur au moins bon (Natro)
            if c["planters"].get(pid) and pid not in placed and not self.o.is_missing(pid):
                return pid
        return None

    def max_planters(self):
        c = self.c
        return min(int(c.get("max", 3)), sum(1 for p in PLANTER_ORDER if c["planters"].get(p)))

    # ------------------------------------------------------------ temps de récolte (ba_SavePlacedPlanter)
    def harvest_seconds(self, field, pid, nectar):
        c = self.c
        nb, sb, grow = grow_table().get(field, {}).get(pid, (1, 1, 1))
        est = self.est(nectar) + self.percents().get(nectar, 0)
        min_pct = est
        for n, m in zip(c["priority"], c["min"]):
            if n == nectar and min_pct <= m:
                min_pct = m
        time_to_cap = max(0.25, ((max(0, 100 - est) / nb) * .24) / sb)
        if nb * sb < 1.2:
            auto = min(time_to_cap, 0.5)
        elif min_pct > est and est <= 90:
            if est > 0:
                bonus = (100 / est) * nb * sb
                auto = (((min_pct - est + bonus) / nb) * .24) / sb
            else:
                auto = grow
        else:
            auto = time_to_cap
        mode = c.get("harvest", "Every")
        if mode == "Auto":
            return int(min(grow, auto + auto / (nb * sb), time_to_cap + time_to_cap / (nb * sb)) * 3600)
        if mode == "Full grown":
            return int(grow * 3600)
        return int(min(grow, float(c.get("interval", 2))) * 3600)

    def save_placed(self, slot, field, pid, nectar):
        c = self.c
        now = time.time()
        secs = self.harvest_seconds(field, pid, nectar)
        nb = grow_table().get(field, {}).get(pid, (1, 1, 1))[0]
        ready = now + secs
        mode = c.get("harvest", "Every")
        if mode == "Every":
            for s in self.o.state:                          # récolter ensemble (Natro)
                if s and now < s.get("ready_at", 0) < ready:
                    ready = s["ready_at"]
        self.o.state[slot] = {"planter": pid, "field": field, "nectar": nectar,
                              "full": mode == "Full grown", "planted_at": now, "ready_at": ready,
                              "est_percent": round(secs * nb / 864, 1), "plus": True}
        if mode != "Full grown":
            for s in self.o.state:
                if s and ready < s.get("ready_at", 0) < ready + 600:
                    s["ready_at"] = ready
        c["last_field"][nectar] = field
        self.o._save()
        self.e.log(f"Planters+: {name_of(pid)} planter in {field} ({NECTAR_SHORT[nectar]}), "
                   f"harvest in {hours_text(secs / 3600)}.")

    # ------------------------------------------------------------ boucle
    def priorities(self):
        out = []
        for n, m in zip(self.c["priority"], self.c["min"]):
            if n == "None" or n not in NECTARS:
                break
            out.append((n, int(m)))
        return out

    def free_slots(self):
        return [i for i in range(3) if not self.o.state[i]]

    def placed(self):
        return sum(1 for s in self.o.state if s)

    def due(self):
        now = time.time()
        if any(self.o.ready(i) for i in range(3)):
            return True
        if (self.c.get("harvest") == "Auto" and self.placed()
                and now - getattr(self, "_auto_check", 0) >= 300):
            return True                                     # un nectar va-t-il déborder ?
        if not self.priorities() or self.placed() >= self.max_planters():
            return False
        placed = {s["planter"] for s in self.o.state if s}
        if not any(self.c["planters"].get(p) and p not in placed and not self.o.is_missing(p)
                   for p in PLANTER_ORDER):
            return False                                    # plus aucun planteur à poser : on farme
        return now >= getattr(self, "_next_try", 0) and bool(self.free_slots())

    def run(self):
        o, c = self.o, self.c
        prios = self.priorities()
        # récolte en avance si un nectar va déborder (« Auto », comme Natro)
        if c.get("harvest") == "Auto" and prios:
            self._auto_check = time.time()
            pct = self.percents(fresh=True)
            for n, _m in prios:
                p, est = pct.get(n, 0), self.est(n)
                if p > 99 or (p > 90 and p + est > 110) or p + est > 120:
                    for s in o.state:
                        if s and s.get("nectar") == n:
                            s["ready_at"] = 0
        for i in range(3):
            if o.ready(i):
                o.harvest(i)
        if not prios:
            return
        maxp = self.max_planters()
        if maxp <= 0 or self.placed() >= maxp or not self.free_slots():
            return
        pct = self.percents(fresh=True)
        # --- étape 1 : remonter chaque nectar à son minimum, par priorité
        for n, mn in prios:
            if self._fill(n, lambda n=n, mn=mn: pct.get(n, 0) + self.est(n) < mn) == "stop":
                return
            if self.placed() >= maxp:
                return
        # --- étape 2 : tous au minimum (ou le seront) : on remplit du plus bas au plus haut
        order = sorted(prios, key=lambda nm: pct.get(nm[0], 0) + self.est(nm[0]))
        for k, (n, _mn) in enumerate(order):
            if k == len(order) - 1:
                cond = lambda: True
            else:
                nxt = order[k + 1][0]
                level_next = pct.get(nxt, 0) + self.est(nxt)
                cond = lambda n=n, lv=level_next: pct.get(n, 0) + self.est(n) <= lv
            if self._fill(n, cond) == "stop" or self.placed() >= maxp:
                return
        self._next_try = time.time() + 10 * 60

    def _fill(self, nectar, wanted):
        """Pose des planteurs pour `nectar` tant que `wanted()` et qu'il reste de la place.
        Renvoie "stop" si on doit arrêter tout (3 planteurs déjà posés en jeu)."""
        o, c = self.o, self.c
        max_nectar = sum(1 for f in NECTAR_FIELDS[nectar] if c["fields"].get(f))
        for slot in self.free_slots():
            n_placed = sum(1 for s in o.state if s and s.get("nectar") == nectar)
            if self.placed() >= self.max_planters() or n_placed >= max_nectar:
                return None
            field = self.next_field(nectar)
            pid = self.next_planter(field) if field else None
            if not field or not pid or not wanted():
                return None
            at_field = False
            for attempt in range(10):
                res = o.place(pid, field, at_field)
                if res == 1:
                    self.save_placed(slot, field, pid, nectar)
                    break
                if res == 2:                                # déjà un planteur ici : champ suivant
                    c["last_field"][nectar] = field
                    field = self.next_field(nectar)
                    pid = self.next_planter(field) if field else None
                    at_field = False
                elif res == 3:
                    o.retry = [time.time() + RETRY_S] * 3
                    self._next_try = time.time() + RETRY_S
                    return "stop"
                elif res == 4:
                    at_field = False
                else:                                       # pas dans l'inventaire : un autre planteur
                    if not o.is_missing(pid):               # dans le sac mais pas posé
                        o.missing[pid] = time.time() + 10 * 60
                    pid = self.next_planter(field)
                    at_field = o.arrived                    # pas encore parti : il faudra y aller
                if not field or not pid:
                    break
            else:
                self.e.log("[!] Planters+: couldn't place a planter in 10 tries; max planters lowered by 1.")
                c["max"] = max(0, int(c.get("max", 3)) - 1)
                o._save()
                return "stop"
        return None
