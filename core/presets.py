"""Presets de récolte par couleur de ruche : les trois champs de Gather, remplis d'un coup.

Couleur des champs et nombre d'abeilles : ceux de Natro (color_field dans quests.py). Réglages de
chaque champ (motif, arroseur, caméra…) : les valeurs de Natro pour ce champ.
"""
from . import config

# (abeilles minimum, champ), du meilleur au plus simple
FIELDS = {
    "Blue": [(15, "Pine Tree"), (5, "Bamboo"), (0, "Blue Flower")],
    "Red": [(35, "Pepper"), (15, "Rose"), (5, "Strawberry"), (0, "Mushroom")],
    "White": [(10, "Pineapple"), (5, "Spider"), (0, "Sunflower"), (0, "Dandelion")],
}
MAIN_MINUTES = {"Blue": 20}              # une ruche bleue gagne à rester : ses ballons se remplissent


def fields(color, bees):
    return [f for need, f in FIELDS[color] if bees >= need][:3]


def slots(color, bees, sprinkler_type=""):
    """Les réglages des champs : le meilleur est activé, les autres sont prêts mais éteints."""
    out = []
    for i, field in enumerate(fields(color, bees)):
        slot = config.field_slot_from_defaults(field, i == 0)
        slot["drift_comp"] = sprinkler_type == "Supreme"      # elle suit le Supreme Saturator
        if i == 0:
            slot["gather_minutes"] = MAIN_MINUTES.get(color, slot["gather_minutes"])
        out.append(slot)
    return out
