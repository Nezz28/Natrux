"""Réglages de Natrux : chargement / sauvegarde en JSON."""
import copy
import json
import os
import re

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETTINGS_DIR = os.path.join(BASE_DIR, "settings")
PATHS_DIR = os.path.join(BASE_DIR, "paths")
CONFIG_FILE = os.path.join(SETTINGS_DIR, "config.json")

# Les 17 champs de Bee Swarm Simulator (ordre de Natro)
FIELDS = [
    "Sunflower", "Dandelion", "Mushroom", "Blue Flower", "Clover",
    "Spider", "Strawberry", "Bamboo", "Pineapple", "Stump",
    "Cactus", "Pumpkin", "Pine Tree", "Rose", "Mountain Top",
    "Coconut", "Pepper",
]

HIVE_PATH = "Ruche (conversion)"


def field_slot_from_defaults(field, enabled):
    """Réglages d'un champ = valeurs par défaut de Natro pour ce champ."""
    from .natro import FIELD_DEFAULTS
    d = FIELD_DEFAULTS.get(field, {})
    return {
        "enabled": enabled,
        "field": field,
        "pattern": d.get("pattern", "Squares"),
        "size": d.get("size", "M"),
        "width": int(d.get("width", 3)),
        "shiftlock": bool(d.get("shiftlock", 0)),
        "invert_fb": bool(d.get("invertFB", 0)),
        "invert_lr": bool(d.get("invertLR", 0)),
        "gather_minutes": int(d.get("gathertime", 10)),
        "bag_percent": int(d.get("percent", 95)),
        "return_type": d.get("convert", "Walk"),
        "sprinkler_loc": d.get("sprinkler", "Center"),
        "sprinkler_dist": int(d.get("distance", 1)),
        "rotate_dir": d.get("camera", "None"),
        "rotate_times": int(d.get("turns", 1)),
        "drift_comp": bool(d.get("drift", 0)),      # recentrage sur le Supreme Saturator
    }


# Réglages par défaut d'un champ, comme FieldDefault de Natro : ceux de Natro (natro/field_defaults.json),
# plus ceux que l'utilisateur a enregistrés avec « Save as field default » (SaveFieldDefault de Natro,
# stockés dans cfg["field_defaults"]). Les slots sont indépendants : changer le champ d'un slot y charge
# le défaut de ce champ (nm_FieldDefaults) ; ces défauts servent aussi aux quêtes (voir quests._quest_slot).
FIELD_SETTING_KEYS = ("pattern", "size", "width", "shiftlock", "invert_fb", "invert_lr",
                      "gather_minutes", "bag_percent", "return_type", "sprinkler_loc", "sprinkler_dist",
                      "rotate_dir", "rotate_times", "drift_comp")


def field_settings(slot):
    """Les réglages de récolte d'un slot (pas `enabled`, ni les clés d'exécution des quêtes…)."""
    return {k: copy.deepcopy(slot[k]) for k in FIELD_SETTING_KEYS if k in slot}


def field_default_slot(cfg, field, enabled=False):
    """nm_FieldDefaults : réglages d'un slot qui reçoit ce champ = défaut enregistré, sinon celui de Natro."""
    slot = field_slot_from_defaults(field, enabled)
    saved = cfg.get("field_defaults", {}).get(field)
    if isinstance(saved, dict):
        slot.update({k: copy.deepcopy(v) for k, v in saved.items() if k in FIELD_SETTING_KEYS})
    slot["field"], slot["enabled"] = field, enabled
    return slot


def save_field_default(cfg, index):
    """Bouton « Save as field default » (nm_SaveFieldDefault) : les réglages de ce slot deviennent le
    défaut de son champ."""
    slot = cfg["field_slots"][index]
    if slot.get("field") in FIELDS:
        cfg.setdefault("field_defaults", {})[slot["field"]] = field_settings(slot)


def apply_field_change(cfg, index):
    """Le slot `index` vient de changer de champ (`field` vaut déjà le nouveau) : il reçoit le défaut de
    ce champ (nm_FieldDefaults). Son état `enabled` est conservé."""
    slot = cfg["field_slots"][index]
    new = field_default_slot(cfg, slot.get("field"), slot.get("enabled", False))
    slot.clear()
    slot.update(new)                  # sur place : les contrôles de l'interface gardent la même référence
    return slot


def reset_slot_to_natro(cfg, index):
    """Bouton « Natro defaults » : ce slot reprend les réglages d'origine de Natro pour son champ
    (le défaut enregistré n'est pas modifié)."""
    slot = cfg["field_slots"][index]
    new = field_slot_from_defaults(slot.get("field", "Sunflower"), slot.get("enabled", False))
    slot.clear()
    slot.update(new)
    return slot


def _clean_field_defaults(raw):
    """Défauts enregistrés valides : champs connus, clés connues."""
    out = {}
    if isinstance(raw, dict):
        for field, saved in raw.items():
            if field in FIELDS and isinstance(saved, dict):
                full = field_slot_from_defaults(field, False)
                full.update({k: v for k, v in saved.items() if k in FIELD_SETTING_KEYS})
                out[field] = field_settings(full)
    return out


def _migrate_profiles(cfg):
    """Ancien système (profil partagé par champ) : ces profils deviennent des défauts enregistrés (ceux
    qui diffèrent de Natro), pour ne rien perdre."""
    old = cfg.pop("field_profiles", None)
    saved = cfg.setdefault("field_defaults", {})
    if isinstance(old, dict):
        for field, prof in _clean_field_defaults(old).items():
            base = field_settings(field_slot_from_defaults(field, False))
            if field not in saved and any(str(base.get(k)) != str(prof.get(k)) for k in prof):
                saved[field] = prof


def _defaults():
    from .natro import COLLECTS, BOOSTERS
    return {
        "field_slots": [
            field_slot_from_defaults("Sunflower", True),
            field_slot_from_defaults("Dandelion", False),
            field_slot_from_defaults("Pine Tree", False),
        ],
        "field_defaults": {},   # défauts de champ enregistrés par l'utilisateur (SaveFieldDefault de Natro)
        "collects": {cid: {"enabled": cid == "clock", "last": 0} for cid, _, _ in COLLECTS},
        "boosters": {bid: {"enabled": False, "last": 0} for bid, _, _, _ in BOOSTERS},
        "custom_collects": [],
        "collect_last": {},
        "hotbar": [{"slot": n, "enabled": False, "interval_s": 60} for n in range(2, 8)],
        # --- comme les réglages de Natro ---
        "hive_slot": 6,
        "hive_bees": 50,
        "move_method": "Cannon",
        "sprinkler_type": "Supreme",
        "move_speed": 28.0,
        "speed_correction": True,
        "detailed_log": True,          # journal détaillé : chaque étape (Settings → Log)      # relire les buffs de vitesse pendant la marche (NewWalk de Natro)
        "key_delay": 20,
        "convert_balloon": "Gather",
        "convert_mins": 30,
        "tool_mode": "Click",          # outil de collecte : Click (clic en continu) / Hold / Off
        "click_interval_ms": 60,
        "use_custom_paths": True,
        "auto_claim_hive": True,
        "theme": "Ultra modern",       # Ultra modern / Frutiger Aero
        # --- boss (comme Natro) ---
        "bosses": {bid: {"enabled": False, "last": 0} for bid in ("king_beetle", "stump_snail", "coco_crab")},
        "snail_mins": 10,              # temps de combat par essai (0 = jusqu'à la mort)
        "mondo": "Off",                # Off / Buff / Kill
        "mondo_loot": "Random",        # Left / Right / Random / Ignore
        "mondo_secs": 120,
        "mondo_last": 0,
        "boss_kills": 0,
        # --- quêtes (Black Bear, Polar Bear, Bucko Bee, Riley Bee) ---
        "quests": {g: {"enabled": False, "progress": "", "last": 0}
                   for g in ("polar", "black", "bucko", "riley")},
        "quest_gather_mins": 5,
        "quest_return": "Walk",
        "quest_watch": True,
        "feed_hive_view": True,              # nourrir par View Hive → Use Item (Beesmas 2026), sinon l'inventaire
        "quest_giveup_min": 30,
        "mob_last": {},
        "quests_done": 0,
        # --- planteurs (comme les « Manual Planters » de Natro) ---
        "planters": {"mode": "Off", "harvest_every": "2 hours", "loot": True,
                     "slots": [{"cycles": []}, {"cycles": []}, {"cycles": []}], "next": [0, 0, 0]},
        "planters_state": [None, None, None],
        # --- mode arrière-plan (gamescope) ---
        "bg_resolution": "1280x720",
        "bg_visible": True,
        "bg_join": True,
        "bg_viewer": True,
        "viewer_fps": 30,              # images/s de la vue en direct (tuile Gather et fenêtre)             # fenêtre « vue du jeu » quand le jeu tourne sans fenêtre
        "autolaunch": "Background",     # F1 sans Roblox ouvert : Background / Window / Off
        "private_server": "",           # lien de serveur privé (facultatif)
        # --- spécifique Linux / Sober ---
        "respawn_delay": 6.0,
        "spawn_mode": "auto",          # auto (détection) / hive / spawn
        "blind_reset_rotation": 0,     # rotations « , » à faire après un reset sans détection
        "convert_max_s": 300,
        "convert_blind_s": 60,
        "convert_extra_s": 0,
        "fast_waits": True,            # attentes fixes revues (voir load)
        "start_delay_s": 3,
        "capture_backend": "auto",
        "vision_enabled": True,
        "game_region": None,
        "bag_method": "natro",         # natro (couleur) / calibrated / off
        "bag_check_interval_s": 1.0,
        "bag": {"p1": None, "p2": None, "empty_ref": None, "threshold": 60, "points": 40},
        "webhook_url": "",
        "auto_rejoin": True,            # rejoindre le serveur privé après une déconnexion / un crash
        "hotkeys_focus_only": True,     # F1 / F2 / F3 seulement quand Natrux a le focus
        "update_check": True,
    "beesmas_mode": "Auto",             # Auto (comme Natro) / On / Off
    "webhook_events": True,             # Discord : récolte, trajets, conversions…
    "webhook_screens": True,            # … avec une capture du jeu
    "webhook_hourly": True,             # rapport en image toutes les heures
        "animations": True,             # petites animations et notifications           # chercher les mises à jour sur GitHub
        "discord_user_id": "",          # pour être mentionné (ping) : reset imprévu, déconnexion, AFK
        "keys": {
            "forward": "KEY_W", "left": "KEY_A", "back": "KEY_S", "right": "KEY_D",
            "rot_left": "KEY_COMMA", "rot_right": "KEY_DOT", "rot_up": "KEY_PAGEUP",
            "rot_down": "KEY_PAGEDOWN", "zoom_in": "KEY_I", "zoom_out": "KEY_O",
            "jump": "KEY_SPACE", "interact": "KEY_E", "shift": "KEY_LEFTSHIFT",
            "menu": "KEY_ESC", "reset": "KEY_R", "confirm": "KEY_ENTER", "leave": "KEY_L",
            "sprinkler": "KEY_1", "chat": "KEY_SLASH",
            "slot2": "KEY_2", "slot3": "KEY_3", "slot4": "KEY_4",
            "slot5": "KEY_5", "slot6": "KEY_6", "slot7": "KEY_7",
        },
        "hotkeys": {
            "start": "KEY_F1", "pause": "KEY_F2", "stop": "KEY_F3",
            "action": "KEY_F8", "record_stop": "KEY_F9",
        },
    }


KEY_LABELS = {
    "forward": "Forward", "left": "Left", "back": "Back", "right": "Right",
    "rot_left": "Camera left", "rot_right": "Camera right",
    "rot_up": "Camera up", "rot_down": "Camera down",
    "zoom_in": "Zoom +", "zoom_out": "Zoom −",
    "jump": "Jump", "interact": "Interact (E)", "shift": "Shift lock",
    "menu": "Menu (Esc)", "reset": "Reset (R)", "confirm": "Confirm (Enter)",
    "sprinkler": "Sprinkler (slot 1)",
    "slot2": "Slot 2", "slot3": "Slot 3", "slot4": "Slot 4",
    "slot5": "Slot 5", "slot6": "Slot 6", "slot7": "Slot 7",
}


def _merge(base, loaded):
    """Fusionne la config chargée dans les valeurs par défaut (ajoute les nouvelles clés)."""
    if isinstance(base, dict) and isinstance(loaded, dict):
        out = copy.deepcopy(base)
        for k, v in loaded.items():
            out[k] = _merge(base[k], v) if k in base else v
        return out
    return loaded


def load():
    os.makedirs(SETTINGS_DIR, exist_ok=True)
    os.makedirs(PATHS_DIR, exist_ok=True)
    defaults = _defaults()
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, encoding="utf-8") as f:
                loaded = json.load(f)
            if loaded.get("version") != 2:      # ancienne version : on repart des réglages Natro
                loaded = {k: loaded[k] for k in ("webhook_url", "move_speed", "capture_backend", "bag")
                          if k in loaded}
            cfg = _merge(defaults, loaded)
            for i, slot in enumerate(cfg["field_slots"]):
                cfg["field_slots"][i] = _merge(field_slot_from_defaults(slot.get("field", "Sunflower"),
                                                                        slot.get("enabled", False)), slot)
            _migrate_profiles(cfg)               # ancien système de profils -> défauts enregistrés
            cfg["field_defaults"] = _clean_field_defaults(cfg.get("field_defaults"))
            # anciennes valeurs françaises -> valeurs anglaises
            cfg["bag_method"] = {"calibre": "calibrated", "aucun": "off"}.get(cfg.get("bag_method"),
                                                                              cfg.get("bag_method"))
            if cfg.get("capture_backend") == "aucune":
                cfg["capture_backend"] = "none"
            if "fast_waits" not in loaded and loaded.get("convert_extra_s") == 3:
                cfg["convert_extra_s"] = 0       # ancienne valeur par défaut : la fin est vue à l'écran
            cfg.pop("disable_tool_use", None)    # ancien réglage : remplacé par tool_mode (Click par défaut)
            cfg["version"] = 2
            return cfg
        except (OSError, ValueError, KeyError, TypeError):
            pass
    defaults["version"] = 2
    return defaults


# ---- import / export ----
PERSONAL_KEYS = ("webhook_url", "private_server")       # jamais exportés sans le demander
RUNTIME_KEYS = ("collect_last", "mob_last", "quests_done", "version", "mondo_last", "boss_kills",
                "inventory_at")


def export_data(cfg, include_personal=False):
    """Réglages à partager : sans tes données perso ni l'état en cours (temps de recharge…)."""
    data = copy.deepcopy(cfg)
    for k in RUNTIME_KEYS:
        data.pop(k, None)
    if not include_personal:
        for k in PERSONAL_KEYS:
            data.pop(k, None)
    for group in ("collects", "boosters", "bosses"):
        for v in data.get(group, {}).values():
            if isinstance(v, dict):
                v.pop("last", None)
    for v in data.get("quests", {}).values():
        if isinstance(v, dict):
            v.pop("progress", None)
            v.pop("last", None)
    for c in data.get("custom_collects", []):
        if isinstance(c, dict):
            c.pop("last", None)
    return {"natrux_settings": 1, "settings": data}


def import_data(cfg, payload, include_personal=False):
    """Fusionne un fichier exporté dans les réglages actuels. Renvoie les nouveaux réglages."""
    if not isinstance(payload, dict) or payload.get("natrux_settings") != 1 \
            or not isinstance(payload.get("settings"), dict):
        raise ValueError("this isn't a Natrux settings file")
    data = copy.deepcopy(payload["settings"])
    for k in RUNTIME_KEYS:
        data.pop(k, None)
    if not include_personal:
        for k in PERSONAL_KEYS:
            data.pop(k, None)
    defaults = _defaults()
    data = {k: v for k, v in data.items() if k in defaults}         # clés inconnues ignorées
    new = _merge(cfg, data)
    for i, slot in enumerate(new.get("field_slots", [])):
        if not isinstance(slot, dict) or slot.get("field") not in FIELDS:
            raise ValueError("a field in this file is unknown")
        new["field_slots"][i] = _merge(field_slot_from_defaults(slot["field"], slot.get("enabled", False)), slot)
    _migrate_profiles(new)
    new["field_defaults"] = _clean_field_defaults(new.get("field_defaults"))
    return new


_LAST_SAVE_TEXT = None


def save(cfg):
    text = json.dumps(cfg, indent=2, ensure_ascii=False)
    global _LAST_SAVE_TEXT
    if text == _LAST_SAVE_TEXT:
        return                     # rien n'a changé : pas de cycle disque pour rien
    os.makedirs(SETTINGS_DIR, exist_ok=True)
    tmp = CONFIG_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, CONFIG_FILE)
    _LAST_SAVE_TEXT = text         # après l'écriture : un échec ne doit pas faire sauter la suivante


# ---- Trajets enregistrés ----

def path_file(name):
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return os.path.join(PATHS_DIR, slug + ".json")


def load_path(name):
    try:
        with open(path_file(name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def save_path(name, events):
    os.makedirs(PATHS_DIR, exist_ok=True)
    data = {"name": name, "events": events}
    with open(path_file(name), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)


def delete_path(name):
    try:
        os.remove(path_file(name))
    except OSError:
        pass


def has_path(name):
    return os.path.exists(path_file(name))
