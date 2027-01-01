#!/usr/bin/env python3
"""Natrux — macro Bee Swarm Simulator pour Linux (Sober), inspirée de Natro Macro.

F1 démarrer · F2 pause · F3 arrêter · F8 lancer l'action en attente · F9 fin d'enregistrement
"""
import math
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox
import json
import shutil
import signal
from tkinter import font as tkfont

try:
    import customtkinter as ctk
except ImportError:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("Natrux", "The “customtkinter” module is missing.\n"
                         "Run install.sh again, or type:\npython3 -m pip install --user customtkinter")
    sys.exit(1)

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps, ImageTk

# Fluidité : à chaque redessin, la barre de défilement de CustomTkinter force Tk à traiter
# TOUT ce qui attend (mise en page et dessin de toute la fenêtre), en plein milieu du reste.
# Au lancement ça fait apparaître la fenêtre morceau par morceau, et au défilement ça saccade.
# Tk redessine de toute façon la barre au prochain moment libre : on retire cet appel.
_ctk_scrollbar_draw = ctk.CTkScrollbar._draw


def _scrollbar_draw(self, no_color_updates=False):
    self._canvas.update_idletasks = _no_idle_flush
    _ctk_scrollbar_draw(self, no_color_updates)


def _no_idle_flush():
    pass


ctk.CTkScrollbar._draw = _scrollbar_draw

_last_conf = {}


def set_if_changed(widget, **kw):
    """configure() seulement si la valeur change : chaque configure redessine le widget, et
    certains textes sont remis 4 fois par seconde (chrono, état, cycles)."""
    key = str(widget)
    old = _last_conf.get(key)
    if old == kw:
        return
    _last_conf[key] = kw
    widget.configure(**kw)

from core import config as C
from core import natro
from core import autostart, background, cursor, filedialog, patterns, presets, pwcapture
from core import bosses, bugrun, extras, machines, memorymatch, night, single, webhook
from core import quests as Q
from core import planters as P
from core.icons import GAME_DIR, badge_icon, field_icon, game_icon, has_game_pictures
from core.inputs import InputListener, VirtualKeyboard, pretty
from core.macro import Engine
from core.screen import BACKENDS, BagMeter, Screen
from core.vision import Vision

APP_TITLE = "Natrux"
APP_VERSION = "1.2"
Engine.version = APP_VERSION
APP_AUTHOR = "Nezz27"
ICON_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "icon.png")
FESTIVE_ICON_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "icon_beesmas.png")


def app_icon():
    """Logo de l'application (ui/icon.png), ou l'hexagone dessiné si le fichier manque.
    Avec un thème Beesmas : le logo de Noël (ui/icon_beesmas.png), sinon le logo avec un bonnet."""
    if FESTIVE:
        try:
            return Image.open(FESTIVE_ICON_FILE).convert("RGBA")
        except OSError:
            pass
    try:
        img = Image.open(ICON_FILE).convert("RGBA")
    except OSError:
        img = hexagon(256, HONEY, ON_HONEY)
    return with_santa_hat(img) if FESTIVE else img


def with_santa_hat(img):
    """Pose un bonnet de Noël en haut à droite du logo (dessiné en 4x puis réduit)."""
    S = 1024
    base = img.convert("RGBA").resize((S, S), Image.LANCZOS)
    hat = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(hat)
    # bonnet rouge qui retombe vers la droite
    d.polygon([(390, 175), (610, 12), (830, 40), (935, 195), (800, 205)], fill="#d7263d")
    d.polygon([(610, 12), (830, 40), (890, 140), (745, 80)], fill="#b01c30")
    # bord en fourrure blanche (au-dessus des yeux)
    d.rounded_rectangle([350, 150, 870, 245], radius=48, fill="#fff8ee")
    # pompon
    d.ellipse([885, 135, 1005, 255], fill="#fff8ee")
    hat = hat.rotate(-10, resample=Image.BICUBIC, center=(620, 150))
    base.alpha_composite(hat)
    return base.resize(img.size, Image.LANCZOS)


def draw_lights(canvas):
    """Guirlande lumineuse (fixe : pas d'animation) en travers de la fenêtre, thème Beesmas."""
    canvas.delete("all")
    w = max(canvas.winfo_width(), 50)
    h = int(canvas.cget("height"))
    colors = ["#d7263d", "#f2c14e", "#63d690", "#7cc7ff", "#fff8ee"]
    step, sag = 46, 5
    pts = []
    for x in range(-step, w + step, step // 2):
        k = (x % step) / step
        pts += [x, 3 + sag * 4 * k * (1 - k)]
    canvas.create_line(*pts, fill=BORDER_2, width=2, smooth=True)
    for i, x in enumerate(range(step // 2, w, step)):
        y = 3 + sag
        c = colors[i % len(colors)]
        canvas.create_oval(x - 4, y + 1, x + 4, y + 11, fill=c, outline="")
        canvas.create_rectangle(x - 2, y - 1, x + 2, y + 2, fill=MUTED, outline="")

# ---------- Thèmes ----------
# Chaque thème donne une couleur à chaque rôle. Le thème choisi (Settings → General) est
# appliqué au démarrage, avant de créer la moindre fenêtre (apply_theme).
THEMES = {
    "Ultra modern": dict(
        BG="#09090b", SIDEBAR="#131316", CARD="#131316", CARD_2="#1c1c20", BORDER="#232328",
        BORDER_2="#3a3a40", HONEY="#facc15", HONEY_HOVER="#fde047", HONEY_DARK="#3b3210",
        TEXT="#fafafa", MUTED="#a1a1aa", GREEN="#4ade80", GREEN_BG="#122a1b", RED="#f87171",
        RED_BG="#2c1515", ON_HONEY="#09090b", SEL="#fafafa", SEL_HOVER="#e4e4e7", ON_SEL="#09090b",
        GOLD_BG="#3b3210", START="#facc15", START_HOVER="#fde047", ON_START="#09090b",
        LIVE_BG="#17171b", BAR="#2a2a30", KNOB="#fafafa", KNOB_HOVER="#ffffff", APPEARANCE="dark",
        FESTIVE=False),
    "Frutiger Aero": dict(
        BG="#cde8f9", SIDEBAR="#f5fbff", CARD="#f5fbff", CARD_2="#e1f1fb", BORDER="#93c6e8",
        BORDER_2="#7fbde4", HONEY="#1a94e0", HONEY_HOVER="#46b2f2", HONEY_DARK="#d3ecfb",
        TEXT="#0e2e4a", MUTED="#3a6383", GREEN="#2f8a0f", GREEN_BG="#dcf4ca", RED="#c62f24",
        RED_BG="#fde3e0", ON_HONEY="#ffffff", SEL="#1a94e0", SEL_HOVER="#46b2f2", ON_SEL="#ffffff",
        GOLD_BG="#d3ecfb", START="#4fb31a", START_HOVER="#6cc932", ON_START="#ffffff",
        LIVE_BG="#dbeefa", BAR="#b9dcf2", KNOB="#ffffff", KNOB_HOVER="#ffffff", APPEARANCE="light",
        FESTIVE=False),
    # Noël dans Bee Swarm : nuit de sapin, rouge Beesmas, or du miel, neige
    "Beesmas": dict(
        BG="#0a1611", SIDEBAR="#11241b", CARD="#11241b", CARD_2="#173126", BORDER="#24463a",
        BORDER_2="#356251", HONEY="#f2c14e", HONEY_HOVER="#f7d27a", HONEY_DARK="#3a2d0f",
        TEXT="#fff8ee", MUTED="#a8c4b5", GREEN="#63d690", GREEN_BG="#123323", RED="#ff6f6f",
        RED_BG="#3b1517", ON_HONEY="#1a1205", SEL="#d7263d", SEL_HOVER="#e94a5d", ON_SEL="#fff8ee",
        GOLD_BG="#3a2d0f", START="#d7263d", START_HOVER="#e94a5d", ON_START="#fff8ee",
        LIVE_BG="#0e1e17", BAR="#21402f", KNOB="#fff8ee", KNOB_HOVER="#ffffff", APPEARANCE="dark",
        FESTIVE=True),
    # la même fête, sur fond rouge Beesmas (vert sapin pour ce qui est choisi)
    "Beesmas Red": dict(
        BG="#4a0e17", SIDEBAR="#5d1420", CARD="#5d1420", CARD_2="#701b29", BORDER="#8a2a3b",
        BORDER_2="#a83d50", HONEY="#f2c14e", HONEY_HOVER="#f7d27a", HONEY_DARK="#4f3510",
        TEXT="#fff5ec", MUTED="#f1c6c6", GREEN="#8ff0b0", GREEN_BG="#1f4a2c", RED="#ffc2c2",
        RED_BG="#300810", ON_HONEY="#2a0a0e", SEL="#2f8a45", SEL_HOVER="#3ea457", ON_SEL="#fff5ec",
        GOLD_BG="#4f3510", START="#2f8a45", START_HOVER="#3ea457", ON_START="#fff5ec",
        LIVE_BG="#410c14", BAR="#7a2232", KNOB="#fff5ec", KNOB_HOVER="#ffffff", APPEARANCE="dark",
        FESTIVE=True),
}
THEME_NAMES = list(THEMES)


def apply_theme(name):
    globals().update(THEMES.get(name) or THEMES["Ultra modern"])


apply_theme("Ultra modern")
R_TILE = 22                # coins des tuiles
R_CTRL = 12                # coins des contrôles

# ---------- Polices (Geist, fournies dans ui/fonts, licence OFL) ----------
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui", "fonts")
_FAM = {}


def install_fonts():
    """Copie les polices Geist dans ~/.local/share/fonts/natrux AVANT de démarrer Tk."""
    try:
        files = [f for f in os.listdir(FONT_DIR) if f.endswith(".ttf")]
    except OSError:
        return
    dst = os.path.expanduser("~/.local/share/fonts/natrux")
    new = False
    try:
        os.makedirs(dst, exist_ok=True)
        for f in files:
            src, d = os.path.join(FONT_DIR, f), os.path.join(dst, f)
            if not os.path.exists(d) or os.path.getsize(d) != os.path.getsize(src):
                shutil.copy2(src, d)
                new = True
    except OSError:
        return
    if new and shutil.which("fc-cache"):
        try:
            subprocess.run(["fc-cache", "-f", dst], capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            pass


def setup_fonts(root):
    fams = set(tkfont.families(root))
    _FAM["sans"] = "Geist" if "Geist" in fams else None
    _FAM["semi"] = "Geist SemiBold" if "Geist SemiBold" in fams else None
    _FAM["mono"] = next((f for f in ("Geist Mono Medium", "Geist Mono", "DejaVu Sans Mono") if f in fams),
                        "monospace")


def font(size=13, bold=False, mono=False):
    if mono:
        return ctk.CTkFont(family=_FAM.get("mono") or "DejaVu Sans Mono", size=size)
    if bold and _FAM.get("semi"):
        return ctk.CTkFont(family=_FAM["semi"], size=size)
    if _FAM.get("sans"):
        return ctk.CTkFont(family=_FAM["sans"], size=size, weight="bold" if bold else "normal")
    return ctk.CTkFont(size=size, weight="bold" if bold else "normal")


def style_seg(seg):
    """CTkSegmentedButton n'a qu'une couleur de texte : on la règle bouton par bouton
    (noir sur la pastille blanche choisie, gris sur les autres). Renvoie la fonction à rappeler."""
    def apply(*_):
        try:
            cur = seg.get()
            for value, b in seg._buttons_dict.items():
                b.configure(text_color=ON_SEL if value == cur else MUTED)
        except (AttributeError, tk.TclError):
            pass
    apply()
    return apply


def internet_ok():
    """Internet marche ? (connexion à roblox.com, 5 s max)"""
    import socket
    try:
        socket.create_connection(("www.roblox.com", 443), timeout=5).close()
        return True
    except OSError:
        return False


def round_image(img, size, radius=None):
    """Image arrondie (cercle par défaut) pour le logo."""
    img = img.convert("RGBA").resize((size * 4, size * 4), Image.LANCZOS)
    mask = Image.new("L", img.size, 0)
    r = img.size[0] // 2 if radius is None else radius * 4
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, img.size[0] - 1, img.size[1] - 1], radius=r, fill=255)
    img.putalpha(mask)
    return img.resize((size, size), Image.LANCZOS)


BAG_RING = 72          # taille de l'anneau du sac (page Gather)
HONEY_CURVE_H = 46     # hauteur minimum de la courbe du miel


# résolutions du mode arrière-plan
BG_RESOLUTIONS = ["1280x720", "1600x900", "1920x1080", "2560x1440"]


def ring_image(pct, size=150, width=12):
    """Anneau de remplissage du sac (rendu en 4x)."""
    s = size * 4
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = width * 4
    box = [w // 2, w // 2, s - w // 2 - 1, s - w // 2 - 1]
    d.arc(box, 0, 360, fill=BORDER, width=w)
    if pct > 0:
        d.arc(box, -90, -90 + 360 * min(pct, 100) / 100, fill=HONEY, width=w)
    return img.resize((size, size), Image.LANCZOS)


def icon(kind, color, size=16):
    """Icônes dessinées (évite les emojis, qui font planter Tk sur certains Linux)."""
    s = size * 4
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if kind == "play":
        d.polygon([(s * .22, s * .12), (s * .22, s * .88), (s * .86, s * .5)], fill=color)
    elif kind == "pause":
        d.rounded_rectangle([s * .2, s * .12, s * .4, s * .88], radius=s * .05, fill=color)
        d.rounded_rectangle([s * .6, s * .12, s * .8, s * .88], radius=s * .05, fill=color)
    elif kind == "stop":
        d.rounded_rectangle([s * .18, s * .18, s * .82, s * .82], radius=s * .1, fill=color)
    return ctk.CTkImage(img.resize((size, size), Image.LANCZOS), size=(size, size))


def hexagon(size, fill, inner=None, inner_ratio=0.55):
    """Petit logo hexagonal (rendu en 4x pour un bord lisse)."""
    s = size * 4
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    def pts(r):
        c = s / 2
        return [(c + r * math.cos(math.radians(60 * i + 30)),
                 c + r * math.sin(math.radians(60 * i + 30))) for i in range(6)]
    d.polygon(pts(s * 0.48), fill=fill)
    if inner:
        d.polygon(pts(s * 0.48 * inner_ratio), fill=inner)
    return img.resize((size, size), Image.LANCZOS)


# =====================================================================
#  Petits composants
# =====================================================================
# Image à gauche du titre de chaque carte (nom pour game_icon : Natro, dessin de Natrux ou le tien)
CARD_PICS = {
    "Your hive": "page:hive", "Movement": "Haste", "Gear and converting": "honey",
    "Natro collectibles": "Wealth Clock", "Memory Match": "Memory Match",
    "My collectibles (recorded paths)": "Paths", "Field boosters": "Free field booster",
    "Blender": "Blender", "Ant Pass and Sticker Printer": "Ant Pass", "Bug run": "Spider",
    "Vicious Bee (Stinger Hunt)": "Vicious Bee", "Sticker Stack": "Sticker Stack",
    "Wind Shrine": "Wind Shrine", "Auto Field Boost": "Free field booster", "Bosses": "King Beetle",
    "Beesmas": "Beesmas", "Repeatable quests": "Black Bear", "Quest gathering": "page:gather",
    "Planters": "PlanterOfPlenty",
    "Hotbar": "Hotbar", "Built-in Natro paths": "NatroLogo", "Test detection": "Focus",
    "Game area": "Screen", "Bag reading": "bag", "Without detection (blind mode)": "Paths",
    "Automation": "General", "Community patterns": "Paths", "Start with the computer": "Timer", "Timing": "Timer", "Backup": "Log", "Theme": "Appearance",
    "Game images (optional)": "Screen", "Discord": "Discord", "Messages": "Discord",
    "Game keys": "Keys", "Screen capture": "Screen", "Background mode (gamescope)": "Background",
    "Updates": "Updates", "Credits": "NatroLogo", "License": "Log",
}
_PIC_CACHE = {}


def card_pic(name, size):
    """CTkImage pour `name` (icône du jeu / de Natro / dessinée, sinon pastille)."""
    key = (name, size)
    if key not in _PIC_CACHE:
        img = game_icon(name, size * 2) or badge_icon(name, size * 2)
        _PIC_CACHE[key] = ctk.CTkImage(img, size=(size, size))
    return _PIC_CACHE[key]


class Card(ctk.CTkFrame):
    def __init__(self, master, title=None, subtitle=None, pic=None, **kw):
        super().__init__(master, fg_color=CARD, corner_radius=R_TILE, border_width=1,
                         border_color=BORDER, **kw)
        self.body = self
        self.pic = None
        if title:
            self.head = ctk.CTkFrame(self, fg_color="transparent")
            self.head.pack(fill="x", padx=20, pady=(18, 0))
            pic = pic or CARD_PICS.get(title)
            if pic:
                self.pic = ctk.CTkLabel(self.head, text="", image=card_pic(pic, 36))
                self.pic.pack(side="left", anchor="n", padx=(0, 12))
            head = ctk.CTkFrame(self.head, fg_color="transparent")     # textes à gauche, interrupteur à droite
            head.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(head, text=title, font=font(16, True), text_color=TEXT).pack(anchor="w")
            if subtitle:
                ctk.CTkLabel(head, text=subtitle, font=font(12), text_color=MUTED,
                             justify="left", wraplength=760).pack(anchor="w")
            self.body = ctk.CTkFrame(self, fg_color="transparent", height=1)
            self.body.pack(fill="x", padx=20, pady=(12, 20))


class _SlotProxy:
    """Le slot sélectionné de la page Gather. Les contrôles de la tuile de réglages lui sont liés une fois
    pour toutes ; changer de slot ne fait que rafraîchir leurs valeurs, au lieu de tout reconstruire."""

    def __init__(self, app):
        self._app = app

    def _d(self):
        return self._app.cfg["field_slots"][self._app.sel_slot]

    def __getitem__(self, k):
        return self._d()[k]

    def __setitem__(self, k, v):
        self._d()[k] = v

    def get(self, k, default=None):
        return self._d().get(k, default)


class Stepper(ctk.CTkFrame):
    """Champ numérique « − valeur + » relié à container[key]."""

    def __init__(self, master, container, key, lo, hi, step=1, cast=int, on_change=None, width=64, bg=None):
        bg = bg or CARD_2
        super().__init__(master, fg_color=bg, corner_radius=R_CTRL)
        self.container, self.key = container, key
        self.lo, self.hi, self.step, self.cast = lo, hi, step, cast
        self.on_change = on_change
        btn = dict(width=28, height=28, corner_radius=9, fg_color="transparent",
                   hover_color=BORDER, text_color=TEXT, font=font(15, True))
        ctk.CTkButton(self, text="−", command=lambda: self.bump(-1), **btn).pack(side="left", padx=2, pady=2)
        self.var = tk.StringVar(value=self._fmt(container[key]))
        self.entry = ctk.CTkEntry(self, textvariable=self.var, width=width, height=28, justify="center",
                                  fg_color=bg, border_width=0, text_color=TEXT, font=font(13))
        self.entry.pack(side="left")
        ctk.CTkButton(self, text="+", command=lambda: self.bump(1), **btn).pack(side="left", padx=2, pady=2)
        self.entry.bind("<Return>", lambda e: self.commit())
        self.entry.bind("<FocusOut>", lambda e: self.commit())

    def _fmt(self, v):
        return f"{v:g}" if isinstance(v, float) else str(v)

    def set_value(self, v):
        v = self.cast(min(max(v, self.lo), self.hi))
        if isinstance(v, float):
            v = round(v, 2)
        self.container[self.key] = v
        self.var.set(self._fmt(v))
        if self.on_change:
            self.on_change()

    def bump(self, direction):
        self.commit(silent=True)
        self.set_value(self.container[self.key] + direction * self.step)

    def commit(self, silent=False):
        try:
            v = float(self.var.get().replace(",", "."))
        except ValueError:
            self.var.set(self._fmt(self.container[self.key]))
            return
        if self.cast is int:
            v = round(v)
        if v != self.container[self.key] or not silent:
            self.set_value(v)


class Badge(ctk.CTkLabel):
    def __init__(self, master, **kw):
        super().__init__(master, text="", corner_radius=7, height=24, font=font(11, True), **kw)

    def set_source(self, custom):
        if custom:
            self.configure(text="  ● Custom path  ", fg_color=GOLD_BG, text_color=HONEY)
        else:
            self.configure(text="  ✓ Natro path  ", fg_color=GREEN_BG, text_color=GREEN)

    def set(self, ok, ok_text="Path OK", no_text="No path"):
        if ok:
            self.configure(text=f"  ✓ {ok_text}  ", fg_color=GREEN_BG, text_color=GREEN)
        else:
            self.configure(text=f"  ✕ {no_text}  ", fg_color=RED_BG, text_color=RED)


def label(master, text, size=13, color=None, bold=False, **kw):
    return ctk.CTkLabel(master, text=text, font=font(size, bold), text_color=color or MUTED, **kw)


_OVERLAY_FONTS = {}


def _ofont(kind, size):
    """Police Geist pour ce qui est dessiné dans l'image du jeu (taille en pixels)."""
    key = (kind, size)
    if key not in _OVERLAY_FONTS:
        name = {"bold": "Geist-SemiBold.ttf", "mono": "GeistMono-Medium.ttf"}.get(kind, "Geist-Regular.ttf")
        try:
            _OVERLAY_FONTS[key] = ImageFont.truetype(os.path.join(FONT_DIR, name), size)
        except OSError:
            _OVERLAY_FONTS[key] = ImageFont.load_default()
    return _OVERLAY_FONTS[key]


def live_overlay_layer(size, phase, res, speed, hover):
    """Calque RVBA (dessiné en 2x puis réduit, pour des bords lisses) : pastilles en haut à gauche
    et barre du bas avec « Pop out » / « Full log », comme les widgets qu'il remplace.
    Renvoie (calque, {bouton: rectangle})."""
    W, H = size
    k = 2
    layer = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)

    def pill(x, y, text, fnt, fill, color, min_w=0, pad=12, h=26):
        tw = d.textlength(text, font=fnt)
        w = max(min_w * k, tw + 2 * pad * k)
        d.rounded_rectangle([x, y, x + w, y + h * k], radius=h * k // 2, fill=fill)
        d.text((x + w / 2, y + h * k / 2), text, font=fnt, fill=color, anchor="mm")
        return x + w

    x = 16 * k
    x = pill(x, 16 * k, "●  LIVE", _ofont("bold", 11 * k), BG, TEXT, min_w=70) + 6 * k
    x = pill(x, 16 * k, res, _ofont("mono", 11 * k), BG, MUTED) + 6 * k
    if speed:
        pill(x, 16 * k, speed, _ofont("bold", 11 * k), HONEY, ON_HONEY)

    bw, bh = round(W * 0.95), 52
    bx0, by1 = (W - bw) // 2, H - 16
    by0 = by1 - bh
    d.rounded_rectangle([bx0 * k, by0 * k, (bx0 + bw) * k, by1 * k], radius=16 * k, fill=BG,
                        outline=BORDER, width=k)
    btns = {}
    right = bx0 + bw - 8
    for name, text in (("log", "Full log"), ("pop", "Pop out")):
        x1, x0 = right, right - 80
        y0 = by0 + (bh - 32) // 2
        d.rounded_rectangle([x0 * k, y0 * k, x1 * k, (y0 + 32) * k], radius=16 * k,
                            fill=BORDER_2 if hover == name else CARD_2, outline=BORDER, width=k)
        d.text(((x0 + x1) / 2 * k, (y0 + 16) * k), text, font=_ofont("bold", 12 * k), fill=TEXT, anchor="mm")
        btns[name] = (x0, y0, x1, y0 + 32)
        right = x0 - 6
    maxw = (right - (bx0 + 14) - 8) * k
    fnt = _ofont("regular", 13 * k)
    while phase and d.textlength(phase, font=fnt) > maxw and len(phase) > 2:
        phase = phase[:-2] + "…"
    d.text(((bx0 + 14) * k, (by0 + bh / 2) * k), phase, font=fnt, fill=MUTED, anchor="lm")
    return layer.resize((W, H), Image.LANCZOS), btns


def small_button(master, text, command, primary=False, danger=False, width=96, bg=None):
    bg = bg or CARD_2
    if primary:
        colors = dict(fg_color=HONEY, hover_color=HONEY_HOVER, text_color=ON_HONEY)
    elif danger:
        colors = dict(fg_color="transparent", hover_color=RED_BG, text_color=RED,
                      border_width=1, border_color=BORDER_2)
    else:
        colors = dict(fg_color=bg, hover_color=BORDER_2, text_color=TEXT, border_width=1, border_color=BORDER)
    return ctk.CTkButton(master, text=text, command=command, width=width, height=32,
                         corner_radius=16, font=font(12, True), **colors)


# =====================================================================
#  Fenêtres de message (à la place des boîtes grises du système)
# =====================================================================
class NatruxDialogs:
    """Mêmes appels que tkinter.messagebox (askyesno, showinfo, showwarning, showerror), mais
    avec le style de Natrux : carte arrondie aux couleurs du thème, pastille d'icône, boutons
    ronds. Bloquant comme l'original ; Entrée = oui / OK, Échap = non / fermer."""
    KINDS = {"info": ("i", "SEL", "ON_SEL"), "warning": ("!", "HONEY", "ON_HONEY"),
             "error": ("×", "RED", "BG"), "question": ("?", "HONEY", "ON_HONEY")}

    def __init__(self):
        self.root = None

    def _show(self, kind, title, message, yes="OK", no=None, parent=None):
        master = parent or self.root
        if master is None or not ctk:           # trop tôt : boîte du système
            from tkinter import messagebox as mb
            return mb.askyesno(title, message) if no else (mb.showinfo(title, message) or True)
        g = globals()
        mark, bg_key, fg_key = self.KINDS[kind]
        win = ctk.CTkToplevel(master, fg_color=g["BG"])
        win.withdraw()                     # montrée une fois remplie et centrée (pas de saut)
        win.title(title)
        win.resizable(False, False)
        win.transient(master)
        result = {"v": False}
        card = ctk.CTkFrame(win, fg_color=g["CARD"], corner_radius=22, border_width=1, border_color=g["BORDER"])
        card.pack(padx=14, pady=14, fill="both", expand=True)
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=22, pady=(20, 0))
        ctk.CTkLabel(head, text=mark, width=36, height=36, corner_radius=18, fg_color=g[bg_key],
                     text_color=g[fg_key], font=font(17, True)).pack(side="left")
        heading = {"info": "Info", "warning": "Heads up", "error": "Something went wrong",
                   "question": title}[kind]
        if kind == "question" and title == APP_TITLE:
            heading = "Natrux"
        label(head, heading, 18, g["TEXT"], True).pack(side="left", padx=12)
        label(card, message, 13, g["MUTED"], justify="left", wraplength=440, anchor="w"
              ).pack(fill="x", padx=22, pady=(14, 18))
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=(0, 20))

        def close(v):
            result["v"] = v
            try:
                win.grab_release()
            except tk.TclError:
                pass
            win.destroy()
        ctk.CTkButton(row, text=yes, command=lambda: close(True), height=38, corner_radius=19,
                      font=font(13, True), fg_color=g["RED"] if kind == "error" and not no else g["HONEY"],
                      hover_color=g["HONEY_HOVER"], text_color=g["BG"] if kind == "error" and not no
                      else g["ON_HONEY"], width=max(96, 9 * len(yes) + 36)).pack(side="right")
        if no:
            ctk.CTkButton(row, text=no, command=lambda: close(False), height=38, corner_radius=19,
                          font=font(13, True), fg_color=g["CARD_2"], hover_color=g["BORDER_2"],
                          text_color=g["TEXT"], border_width=1, border_color=g["BORDER"],
                          width=max(90, 9 * len(no) + 36)).pack(side="right", padx=8)
        win.bind("<Return>", lambda _e: close(True))
        win.bind("<Escape>", lambda _e: close(False))
        win.protocol("WM_DELETE_WINDOW", lambda: close(False))
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        try:
            x = master.winfo_rootx() + (master.winfo_width() - w) // 2
            y = master.winfo_rooty() + (master.winfo_height() - h) // 3
            win.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        except tk.TclError:
            pass
        win.deiconify()
        win.lift()
        win.focus_force()
        try:
            win.wait_visibility()
            win.grab_set()
        except tk.TclError:
            pass
        master.wait_window(win)
        return result["v"]

    def askyesno(self, title, message, yes="Yes", no="No", parent=None, **_kw):
        return self._show("question", title, message, yes, no, parent)

    def showinfo(self, title, message, parent=None, **_kw):
        self._show("info", title, message, parent=parent)
        return "ok"

    def showwarning(self, title, message, parent=None, **_kw):
        self._show("warning", title, message, parent=parent)
        return "ok"

    def showerror(self, title, message, parent=None, **_kw):
        self._show("error", title, message, parent=parent)
        return "ok"


messagebox = NatruxDialogs()


# =====================================================================
#  Application
# =====================================================================
class App:
    PAGES = [
        ("gather", "Gather", "Fields, patterns and sprinklers — Natro settings"),
        ("hive", "Hive", "Hive slot, movement, gear"),
        ("collect", "Collect/Kill", "Clock, dispensers, bosses and your own collectibles"),
        ("boost", "Boost", "Field boosters and hotbar items"),
        ("planters", "Planters", "Plant and harvest your planters — like Natro (Manual and Planters+)"),
        ("quests", "Quests", "Repeatable quests: Black Bear, Polar Bear, Bucko Bee, Riley Bee"),
        ("beesmas", "Beesmas", "Beesmas collectibles and the Honey Wreath — like Natro"),
        ("settings", "Settings", "Keys, Discord, look, detection, background mode, paths, log and updates"),
    ]

    # Barre du haut : un onglet peut regrouper plusieurs pages, choisies par des sous-onglets
    # à droite du titre (la barre débordait avec une page = un onglet).
    NAV = [("Gather", ["gather"]), ("Hive", ["hive"]), ("Collect", ["collect", "beesmas"]),
           ("Boost", ["boost", "planters"]), ("Quests", ["quests"]), ("Settings", ["settings"])]

    def __init__(self, root):
        self.root = root
        self.cfg = C.load()
        if self.cfg.get("bg_resolution") not in BG_RESOLUTIONS:
            self.cfg["bg_resolution"] = "1280x720"          # taille retirée (144p, 4K, 8K, 16K)
        self.q = queue.Queue()
        self.engine = None
        self.pending = None
        self.recording_name = None
        self._save_job = None
        self.badges = {}           # clé -> liste de Badge
        self.key_labels = {}
        self.started_at = None
        self.pages = {}
        self.nav_buttons = {}

        self.kb = None
        self.kb_error = None
        try:
            self.kb = VirtualKeyboard()
        except Exception as exc:  # noqa: BLE001
            self.kb_error = str(exc)

        self.listener = InputListener(lambda name: self.q.put(("hotkey", name)))
        self.listener.hotkeys = set(self.cfg["hotkeys"].values())
        self.listener.start()

        # La fenêtre reste cachée pendant qu'on la construit, puis s'affiche d'un coup, déjà dessinée
        # (sinon on voit les cartes et les boutons apparaître et sauter pendant 1 à 2 secondes).
        self.root.withdraw()
        self._build()
        self.show_page("gather")
        self.refresh_paths()
        self.root.after(30000, self._reconnect_tick)
        self.root.update_idletasks()
        # Transparente le temps du tout premier dessin (Tk ne dessine les cartes arrondies qu'une
        # fois la fenêtre à l'écran), puis visible d'un coup : pas d'« squelette » gris au lancement.
        try:
            self.root.attributes("-alpha", 0.0)
        except tk.TclError:
            pass
        self.root.deiconify()
        self.root.update()
        try:
            self.root.attributes("-alpha", 1.0)
        except tk.TclError:
            pass
        self.root.after(100, self._poll)
        self.root.after(1500, self._startup_checks)
        self.root.after(2500, self._update_watch)
        self.root.after(1000, self._preview_tick)
        self.root.after(300, self._start_stream)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ---------------- utilitaires ----------------
    def log(self, msg):
        self.q.put(("log", msg))

    def status(self, msg):
        self.q.put(("status", msg))

    def schedule_save(self):
        if self._save_job:
            self.root.after_cancel(self._save_job)
        self._save_job = self.root.after(600, self.save_now)

    def save_now(self):
        self._save_job = None
        try:
            C.save(self.cfg)
        except OSError as exc:
            self.log(f"Could not save settings: {exc}")

    def switch(self, master, container, key, text="", command=None):
        """Interrupteur : rond à l'intérieur d'un rail un peu plus grand (le réglage par défaut
        de CustomTkinter fait déborder le rond du rail, ce qui avait l'air buggé)."""
        var = tk.BooleanVar(value=bool(container.get(key)))
        holder = []

        def paint():
            if holder:
                holder[0].configure(border_color=HONEY if var.get() else BORDER_2)

        def changed():
            container[key] = bool(var.get())
            paint()
            self.schedule_save()
            if command:
                command()
        sw = ctk.CTkSwitch(master, text=text, variable=var, onvalue=True, offvalue=False,
                           width=100 if text else 46, switch_width=42, switch_height=24,
                           corner_radius=12, border_width=3, button_length=0,
                           command=changed, progress_color=HONEY, button_color=KNOB,
                           button_hover_color=KNOB_HOVER, fg_color=BORDER_2, text_color=TEXT,
                           font=font(13))
        holder.append(sw)
        sw._nx_var, sw._nx_paint = var, paint          # pour rafraîchir la valeur sans reconstruire
        paint()
        return sw

    def option(self, master, container, key, values, width=150, command=None, bg=None):
        var = tk.StringVar(value=container[key])

        def changed(value):
            container[key] = value
            self.schedule_save()
            if command:
                command()
        bg = bg or CARD_2
        return ctk.CTkOptionMenu(master, values=values, variable=var, command=changed, width=width,
                                 height=32, corner_radius=R_CTRL, fg_color=bg, button_color=bg,
                                 button_hover_color=BORDER_2, text_color=TEXT, font=font(13),
                                 dropdown_fg_color=CARD_2, dropdown_hover_color=BORDER,
                                 dropdown_text_color=TEXT, dropdown_font=font(13))

    def stepper(self, master, container, key, lo, hi, step=1, cast=int, width=56, bg=None):
        return Stepper(master, container, key, lo, hi, step, cast, self.schedule_save, width, bg)

    def game_pic(self, master, name, size=28, keep_space=True):
        """Ton image du jeu pour `name`, ou None si tu n'as pas mis d'images du jeu. Si tu en as
        mis mais pas pour celui-ci, un espace vide garde les noms alignés."""
        img = game_icon(name, size * 2) or badge_icon(name, size * 2)     # toujours une image
        return ctk.CTkLabel(master, text="", image=ctk.CTkImage(img, size=(size, size)))

    def add_badge(self, master, key):
        b = Badge(master)
        self.badges.setdefault(key, []).append(b)
        return b

    # ---------------- structure ----------------
    def _build(self):
        ctk.set_appearance_mode(APPEARANCE)
        self.root.title(f"{APP_TITLE} v{APP_VERSION}")
        self.root.geometry("1180x760")
        self.root.minsize(1140, 680)
        self.root.configure(fg_color=BG)
        try:
            self._icon_photo = ImageTk.PhotoImage(app_icon().resize((128, 128), Image.LANCZOS))
            self.root.iconphoto(True, self._icon_photo)
        except tk.TclError:
            pass

        setup_fonts(self.root)
        messagebox.root = self.root
        hk = self.cfg["hotkeys"]

        # ---- barre du haut : logo · menus · état et boutons ----
        top = ctk.CTkFrame(self.root, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(12 if FESTIVE else 16, 0))
        brand = ctk.CTkFrame(top, fg_color=CARD, corner_radius=22, border_width=1, border_color=BORDER)
        brand.pack(side="left")
        self._logo_img = ctk.CTkImage(round_image(app_icon(), 64), size=(32, 32))
        ctk.CTkLabel(brand, image=self._logo_img, text="").pack(side="left", padx=(10, 8), pady=6)
        label(brand, "Natrux", 15, TEXT, True).pack(side="left", padx=(0, 16))

        right = ctk.CTkFrame(top, fg_color="transparent")
        right.pack(side="right")
        pill = ctk.CTkFrame(right, fg_color=CARD, corner_radius=22, border_width=1, border_color=BORDER)
        pill.pack(side="left", padx=(0, 8))
        self._state_pill = pill
        self.state_dot = ctk.CTkLabel(pill, text="●", font=font(12), text_color=MUTED, width=14)
        self.state_dot.pack(side="left", padx=(14, 4), pady=9)
        self.state_text = label(pill, "Ready", 13, MUTED, anchor="w")
        self.state_text.pack(side="left", padx=(0, 16))
        btn = dict(height=42, corner_radius=21, font=font(14, True))
        self.btn_start = ctk.CTkButton(right, text=f"Start   {pretty(hk['start'])}", command=self.start, width=112,
                                       fg_color=START, hover_color=START_HOVER, text_color=ON_START, **btn)
        self.btn_pause = ctk.CTkButton(right, text=f"Pause   {pretty(hk['pause'])}", command=self.pause, width=96,
                                       fg_color=CARD, hover_color=CARD_2, text_color=TEXT,
                                       border_width=1, border_color=BORDER, **btn)
        self.btn_stop = ctk.CTkButton(right, text=f"Stop   {pretty(hk['stop'])}", command=self.stop, width=88,
                                      fg_color=CARD, hover_color=RED_BG, text_color=RED,
                                      border_width=1, border_color=BORDER, **btn)
        self.btn_start.pack(side="left")
        self._shown_running = False

        nav = ctk.CTkFrame(top, fg_color=CARD, corner_radius=22, border_width=1, border_color=BORDER)
        nav.pack(side="left", expand=True)
        self._nav_last = {}                            # onglet -> dernière page ouverte
        for i, (title, keys) in enumerate(self.NAV):
            b = ctk.CTkButton(nav, text=title, width=20, height=34, corner_radius=17, font=font(13, True),
                              fg_color="transparent", hover_color=CARD_2, text_color=MUTED,
                              command=lambda t=title, k=keys: self.show_page(self._nav_last.get(t, k[0])))
            # assez loin du bord arrondi : sinon les coins carrés du bouton dépassent (thèmes clairs)
            b.pack(side="left", padx=(9 if i == 0 else 0, 9 if i == len(self.NAV) - 1 else 0), pady=5)
            self.nav_buttons[title] = b

        if FESTIVE:                                    # thème Beesmas : guirlande sous la barre
            lights = tk.Canvas(self.root, height=16, bg=BG, highlightthickness=0, bd=0)
            lights.pack(fill="x", padx=16, pady=(4, 0))
            lights.bind("<Configure>", lambda e: draw_lights(lights))

        # ---- zone principale ----
        main = ctk.CTkFrame(self.root, fg_color=BG, corner_radius=0)
        main.pack(fill="both", expand=True)
        self.title_row = ctk.CTkFrame(main, fg_color="transparent")
        self.title_row.pack(fill="x", padx=32, pady=(22, 2))
        self.page_icon = ctk.CTkLabel(self.title_row, text="")       # image du jeu, si tu en as
        self._page_icons = {}
        titles = ctk.CTkFrame(self.title_row, fg_color="transparent")
        titles.pack(side="left")
        self.page_title = label(titles, "", 34, TEXT, True)
        self.page_title.pack(anchor="w")
        self.page_sub = label(titles, "", 14)
        self.page_sub.pack(anchor="w")
        self._titles_box = titles
        # sous-onglets des pages regroupées (Collect : Collect/Kill · Beesmas…)
        self._subnavs, self._sub_buttons = {}, {}
        names = {key: title for key, title, _ in self.PAGES}
        for title, keys in self.NAV:
            if len(keys) < 2:
                continue
            box = ctk.CTkFrame(self.title_row, fg_color=CARD, corner_radius=22, border_width=1,
                               border_color=BORDER)
            for i, key in enumerate(keys):
                b = ctk.CTkButton(box, text=names[key], width=20, height=34, corner_radius=17,
                                  font=font(13, True), fg_color="transparent", hover_color=CARD_2,
                                  text_color=MUTED, command=lambda k=key: self.show_page(k))
                b.pack(side="left", padx=(9 if i == 0 else 0, 9 if i == len(keys) - 1 else 0), pady=5)
                self._sub_buttons[key] = b
            self._subnavs[title] = box

        # ---- pages ----
        self.content = ctk.CTkFrame(main, fg_color="transparent")
        self.content.pack(fill="both", expand=True, padx=16, pady=(8, 16))
        builders = {
            "gather": self._page_gather, "hive": self._page_hive,
            "collect": self._page_collect,
            "boost": lambda p: (self._page_boost(p), self._page_hotbar(p), self._boost_extras(p)),
            "quests": self._page_quests, "beesmas": self._page_beesmas,
            "planters": self._page_planters,
            "settings": self._page_settings,
        }
        self.scrollables = []
        # Toutes les pages sont posées l'une sur l'autre (même case de la grille) : changer de
        # page = mettre la bonne devant. Rien n'est re-disposé ni redessiné, c'est instantané.
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)
        for key, _, _ in self.PAGES:
            if key in ("settings", "gather"):           # Gather tient dans la fenêtre : pas de défilement
                frame = ctk.CTkFrame(self.content, fg_color="transparent")
            else:
                frame = self.scroll_frame(self.content)
            builders[key](frame)
            frame.grid(row=0, column=0, sticky="nsew")
            self.pages[key] = frame
        self.current_page = None
        self._wheel_acc = 0.0
        # Molette : CustomTkinter n'écoute que <Button-4>/<Button-5> sous Linux, alors que
        # Tk 8.7/9 (Python 3.13+ sur Fedora/Nobara) envoie <MouseWheel> : les pages ne
        # défilaient pas. On gère les deux nous-mêmes (remplace les gestionnaires de CTk).
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.root.bind_all(seq, self._on_wheel)
        self._last_size = None
        self.root.bind("<Configure>", self._on_root_resize, add="+")

    def scroll_frame(self, master):
        f = ctk.CTkScrollableFrame(master, fg_color="transparent", scrollbar_button_color=CARD_2,
                                   scrollbar_button_hover_color=BORDER)
        self.scrollables.append(f)
        return f

    def _on_root_resize(self, event):
        if event.widget is not self.root:
            return
        size = (event.width, event.height)
        if size != self._last_size:
            self._last_size = size
            self._schedule_repaint()

    def _schedule_repaint(self, *_):
        if getattr(self, "_repaint_job", None):
            self.root.after_cancel(self._repaint_job)
        self._repaint_job = self.root.after(120, self._repaint_now)

    def _repaint_now(self):
        self._repaint_job = None
        if self.current_page:
            self._repaint_page(self.current_page)

    def _on_wheel(self, event):
        try:
            under = self.root.tk.call("winfo", "containing", event.x_root, event.y_root)
            if not under or self.root.tk.call("winfo", "class", under) == "Menu":
                return
        except tk.TclError:
            return
        under = str(under)
        # zone défilante visible la plus « profonde » sous la souris (page, ou onglet de Settings)
        target = None
        for f in self.scrollables:
            base = str(f._parent_frame)
            if (under == base or under.startswith(base + ".")) and f._parent_frame.winfo_ismapped():
                if target is None or len(base) > len(str(target._parent_frame)):
                    target = f
        if target is None:                      # Log (zone de texte), barre latérale, en-tête…
            return
        canvas = target._parent_canvas
        if event.num == 4:
            steps = -1
        elif event.num == 5:
            steps = 1
        else:
            delta = event.delta or 0
            self._wheel_acc += -delta if sys.platform == "darwin" else -delta / 120
            steps = int(self._wheel_acc)
            self._wheel_acc -= steps
        if not steps or canvas.yview() == (0.0, 1.0):
            return
        try:
            inc = float(canvas.cget("yscrollincrement")) or 1.0
        except (tk.TclError, ValueError):
            inc = 1.0
        canvas.yview_scroll(steps * max(1, round(60 / inc)), "units")   # ~60 px par cran
        return "break"

    def show_page(self, key):
        self.current_page = key
        # Gather a son titre dans sa première tuile
        if key == "gather":
            self.title_row.pack_forget()
        elif not self.title_row.winfo_ismapped():
            self.title_row.pack(fill="x", padx=32, pady=(22, 2), before=self.content)
        self._raise(self.pages[key])
        group = next(t for t, keys in self.NAV if key in keys)
        self._nav_last[group] = key
        for name, b in [*self.nav_buttons.items(), *self._sub_buttons.items()]:
            active = name in (group, key)
            b.configure(hover_color=SEL_HOVER if active else CARD_2, fg_color=SEL if active else "transparent",
                        text_color=ON_SEL if active else MUTED)
        for t, box in self._subnavs.items():
            if t == group:
                box.pack(side="right")
            else:
                box.pack_forget()
        _, title, sub = next(p for p in self.PAGES if p[0] == key)
        self.page_title.configure(text=title)
        self.page_sub.configure(text=sub)
        if key not in self._page_icons:
            img = game_icon(f"page:{key}", 128)
            self._page_icons[key] = ctk.CTkImage(img, size=(64, 64)) if img is not None else None
        if self._page_icons[key] is not None:
            self.page_icon.configure(image=self._page_icons[key])
            self.page_icon.pack(side="left", padx=(0, 16), before=self._titles_box)
        else:
            self.page_icon.pack_forget()

    @staticmethod
    def _raise(frame):
        """Met une page devant les autres (pour un CTkScrollableFrame : son cadre extérieur)."""
        outer = getattr(frame, "_parent_frame", frame)
        tk.Misc.tkraise(outer)

    def _repaint_page(self, key):
        """Force un redessin complet de la page affichée. Sous Wayland (XWayland), Tk ne reçoit
        pas toujours l'ordre de repeindre quand la mise en page bouge (titre masqué sur Gather,
        défilement, redimensionnement) : des bandes noires ou des tuiles coupées restaient à
        l'écran. Élargir la zone d'1 px puis la remettre oblige chaque tuile à se redessiner."""
        if self.current_page != key:
            return
        f = self.pages[key]
        canvas = getattr(f, "_parent_canvas", None)
        if canvas is None:
            return
        try:
            self.root.update_idletasks()
            w = canvas.winfo_width()
            canvas.itemconfigure(f._create_window_id, width=w + 1)
            self.root.update_idletasks()
            canvas.itemconfigure(f._create_window_id, width=w)
        except tk.TclError:
            pass

    # ---------------- page Récolte ----------------
    def segmented(self, master, container, key, values, command=None, cast=str, width=None, labels=None):
        # labels : texte affiché pour chaque valeur enregistrée (ex. {"off": "Off"})
        labels = {str(k): v for k, v in (labels or {}).items()}
        to_value = {labels.get(str(v), str(v)): str(v) for v in values}
        var = tk.StringVar(value=labels.get(str(container[key]), str(container[key])))
        restyle = []

        def changed(shown):
            container[key] = cast(to_value.get(shown, shown))
            self.schedule_save()
            if restyle:
                restyle[0]()
            if command:
                command()
        kw = {"width": width} if width else {}
        seg = ctk.CTkSegmentedButton(master, values=list(to_value), variable=var, command=changed,
                                     height=32, corner_radius=R_CTRL, fg_color=CARD_2, selected_color=SEL,
                                     selected_hover_color=SEL_HOVER, unselected_color=CARD_2,
                                     unselected_hover_color=BORDER_2, text_color=MUTED,
                                     font=font(12, True), border_width=3, **kw)
        restyle.append(style_seg(seg))
        seg.restyle = restyle[0]
        return seg

    def _page_gather(self, page):
        """Gather en tuiles : champs · vue du jeu en direct · sac · miel par heure · réglages du champ."""
        self.gather_page = page
        slots = self.cfg["field_slots"]
        self.sel_slot = next((i for i, sl in enumerate(slots) if sl.get("enabled")), 0)
        rows = []
        for weights in ((5, 7), (3, 9)):             # largeurs des tuiles, sur 12 (tout tient sans défiler)
            r = ctk.CTkFrame(page, fg_color="transparent")
            if rows:
                r.pack(fill="x", padx=(6, 6), pady=(0, 6))
            else:                                    # la 1re rangée (vue du jeu) prend la hauteur en plus
                r.pack(fill="both", expand=True, padx=(6, 6), pady=(6, 0))
            for c, w in enumerate(weights):
                r.grid_columnconfigure(c, weight=w, uniform=f"row{len(rows)}")
            r.grid_rowconfigure(0, weight=1)
            rows.append(r)
        g = dict(padx=7, pady=5, sticky="nsew")

        def tile(row, col, span, color=None, master=None):
            color = color or CARD
            t = ctk.CTkFrame(master or rows[row], fg_color=color, corner_radius=R_TILE, border_width=1,
                             border_color=BORDER)
            if master is None:
                t.grid(row=0, column=col, **g)
            return t

        # -- champs
        self.fields_tile = tile(0, 0, 5)
        # -- vue du jeu
        live = tile(0, 1, 7, LIVE_BG)
        live.configure(height=196)
        self.live_tile = live
        self.live_placeholder = label(live, "The live game view shows here in background mode\n"
                                            "(Settings → Background).", 13, MUTED, justify="center")
        self.live_placeholder.place(relx=0.5, rely=0.5, anchor="center")
        self.live_img = tk.Label(live, bg=LIVE_BG, bd=0, highlightthickness=0)
        self._live_photo = None
        self._live_on = False
        tags = ctk.CTkFrame(live, fg_color="transparent")
        self._live_overlays = [tags]
        tags.place(x=16, y=16)
        ctk.CTkLabel(tags, text="●  LIVE", font=font(11, True), text_color=TEXT, fg_color=BG, corner_radius=13,
                     height=26, width=70).pack(side="left", padx=(0, 6))
        self.live_res = ctk.CTkLabel(tags, text=self._live_res_text(None),
                                     font=font(11, mono=True), text_color=MUTED, fg_color=BG, corner_radius=13,
                                     height=26)
        self.live_res.pack(side="left")
        # vitesse lue à l'écran par la macro (haste, ours…), mise à jour en direct
        self.live_speed = ctk.CTkLabel(tags, text="", font=font(11, True), text_color=ON_HONEY,
                                       fg_color=HONEY, corner_radius=13, height=26)
        self._live_speed_text = None
        bar = ctk.CTkFrame(live, fg_color=BG, corner_radius=16, border_width=1, border_color=BORDER)
        self._live_overlays.append(bar)
        bar.place(relx=0.5, rely=1, y=-16, anchor="s", relwidth=0.95)
        self.live_phase = label(bar, "Ready", 13, MUTED, anchor="w")
        self.live_phase.pack(side="left", padx=14, pady=10, fill="x", expand=True)
        small_button(bar, "Full log", lambda: self.open_settings("Log"), width=80, bg=CARD_2
                     ).pack(side="right", padx=8)
        small_button(bar, "Pop out", self.open_viewer, width=80, bg=CARD_2).pack(side="right")
        # Quand l'image du jeu est là, ces étiquettes et la barre sont dessinées DANS l'image
        # (Tk ne sait pas faire de transparence : sinon des rectangles noirs les entourent).
        self._overlay_place = {tags: dict(x=16, y=16),
                               bar: dict(relx=0.5, rely=1, y=-16, anchor="s", relwidth=0.95)}
        self._overlay_spec = None
        self._overlay_cache = (None, None)
        self._live_btns = {}
        self._live_hover = None
        self.live_img.bind("<Button-1>", self._live_click)
        self.live_img.bind("<Motion>", self._live_motion)
        self.live_img.bind("<Leave>", lambda e: self._live_motion(None))

        # -- sac et miel par heure, l'un sur l'autre
        side = ctk.CTkFrame(rows[1], fg_color="transparent")
        side.grid(row=0, column=0, sticky="nsew", padx=7, pady=5)
        bag = tile(1, 0, 3, master=side)
        bag.pack(fill="x", pady=(0, 6))
        self._tile_head(bag, "Bag", "bag")
        bag_row = ctk.CTkFrame(bag, fg_color="transparent")
        bag_row.pack(fill="x", padx=16, pady=(4, 10))
        self._bag_img = ctk.CTkImage(ring_image(0), size=(BAG_RING, BAG_RING))
        self.bag_ring = ctk.CTkLabel(bag_row, image=self._bag_img, text="—", compound="center",
                                     font=font(20, True), text_color=TEXT)
        self.bag_ring.pack(side="left")
        self.stat_bag = self.bag_ring
        self._bag_shown = None
        self.bag_note = label(bag_row, "", 11, wraplength=120, justify="left")
        self.bag_note.pack(side="left", padx=(12, 0))

        honey = tile(1, 1, 3, master=side)
        honey.pack(fill="both", expand=True)
        self._tile_head(honey, "Honey / hour", "honey")
        # en bas : temps, cycles et miel de la session, sur trois colonnes
        mini = ctk.CTkFrame(honey, fg_color="transparent")
        mini.pack(fill="x", padx=20, pady=(6, 12), side="bottom")
        for col, (name, attr, start) in enumerate([("Time", "stat_time", "0:00:00"), ("Cycles", "stat_cycles", "0"),
                                                   ("Session", "stat_session", "—")]):
            mini.grid_columnconfigure(col, weight=1)
            box = ctk.CTkFrame(mini, fg_color="transparent")
            box.grid(row=0, column=col, sticky=("w", "", "e")[col])
            label(box, name, 11).pack(anchor="w")
            w = label(box, start, 13, TEXT)
            w.configure(font=font(13, mono=True), height=18)
            w.pack(anchor="w")
            setattr(self, attr, w)
        top = ctk.CTkFrame(honey, fg_color="transparent")
        top.pack(fill="x", padx=20, pady=(4, 0))
        self.stat_honey = label(top, "", 26, TEXT, True)
        self.honey_unit = label(top, "", 13, MUTED)
        self.stat_honey.pack(side="left")
        self.honey_unit.pack(side="left", padx=(6, 0), pady=(8, 0))
        self.honey_curve = tk.Canvas(honey, width=10, height=HONEY_CURVE_H, bg=CARD, highlightthickness=0, bd=0)
        self.honey_curve.pack(fill="both", expand=True, padx=20, pady=(4, 0))
        self.honey_curve.bind("<Configure>", lambda e: self._draw_honey_curve())

        # -- réglages du champ choisi
        self.slot_tile = tile(1, 1, 9)
        self._render_gather()
        self._update_honey()

    def _tile_head(self, tile, text, pic):
        head = ctk.CTkFrame(tile, fg_color="transparent")
        head.pack(anchor="w", padx=20, pady=(12, 0))
        p = self.game_pic(head, pic, 22, keep_space=False)
        if p:
            p.pack(side="left", padx=(0, 8))
        label(head, text, 13).pack(side="left")

    def _render_gather(self):
        """(Re)dessine la tuile des champs et celle des réglages du champ choisi."""
        self.badges = {k: v for k, v in self.badges.items() if k[0] != "slot"}
        self._build_fields()
        self._render_slot()
        self.refresh_paths()

    def _render_fields(self):
        """Liste des champs : rafraîchie sur place si elle existe déjà, construite sinon."""
        if getattr(self, "_field_rows", None) and all(r["row"].winfo_exists() for r in self._field_rows):
            self._refresh_field_rows()
        else:
            self._build_fields()

    def _refresh_field_rows(self):
        for i, (slot, r) in enumerate(zip(self.cfg["field_slots"], self._field_rows)):
            sel = i == self.sel_slot
            on = slot.get("enabled")
            r["row"].configure(fg_color=CARD_2 if sel else CARD)
            if r["field"] != slot["field"]:
                r["field"] = slot["field"]
                r["thumb"].configure(image=ctk.CTkImage(field_icon(slot["field"], 96), size=(34, 34)))
            r["n1"].configure(text=slot["field"], text_color=TEXT if on else MUTED)
            r["n2"].configure(text=f"{slot['pattern']} · {slot['size']} · {slot['gather_minutes']} min"
                              if on else "Off")
            r["sw"]._nx_var.set(bool(on))
            r["sw"]._nx_paint()

    def _build_fields(self):
        t = self.fields_tile
        for w in t.winfo_children():
            w.destroy()
        top = ctk.CTkFrame(t, fg_color="transparent")
        top.pack(fill="x", padx=22, pady=(10, 4))
        label(top, "Gather", 28, TEXT, True).pack(side="left")
        preset = {"v": "Presets"}
        self.option(top, preset, "v", ["Blue hive", "Red hive", "White hive"], 112,
                    command=lambda: self.gather_preset(preset["v"].split()[0])).pack(side="right")
        label(top, "In order, then loop.", 12).pack(side="left", padx=(12, 0), pady=(10, 0))
        self._field_rows = []
        for i, slot in enumerate(self.cfg["field_slots"]):
            sel = i == self.sel_slot
            row = ctk.CTkFrame(t, fg_color=CARD_2 if sel else CARD, corner_radius=16)
            row.pack(fill="x", padx=14, pady=1)
            thumb = ctk.CTkLabel(row, text="", image=ctk.CTkImage(field_icon(slot["field"], 96), size=(34, 34)))
            thumb.pack(side="left", padx=(8, 12), pady=3)
            names = ctk.CTkFrame(row, fg_color="transparent")
            names.pack(side="left", fill="x", expand=True)
            on = slot.get("enabled")
            n1 = label(names, slot["field"], 14, TEXT if on else MUTED, True, anchor="w")
            n1.pack(anchor="w")
            n2 = label(names, f"{slot['pattern']} · {slot['size']} · {slot['gather_minutes']} min" if on else "Off",
                       11, MUTED, anchor="w")
            n2.pack(anchor="w")
            sw = self.switch(row, slot, "enabled", "", command=lambda: self.root.after(10, self._render_fields))
            sw.pack(side="right", padx=(0, 6))
            self._field_rows.append(dict(row=row, thumb=thumb, n1=n1, n2=n2, sw=sw, field=slot["field"]))
            for w in (row, thumb, names, n1, n2):
                w.bind("<Button-1>", lambda e, i=i: self._select_slot(i))
                w.configure(cursor="hand2")

    def _select_slot(self, i):
        if i == self.sel_slot:
            return
        self.sel_slot = i
        menu = getattr(self, "_slot_menu", None)
        if getattr(self, "_slot_ctrls", None) and menu is not None and menu.winfo_exists():
            self._slot_head.configure(text=f"Field {i + 1}")
            menu.set(self.cfg["field_slots"][i]["field"])
            for lst in self.badges.values():              # le badge de trajet suit le slot affiché
                if self._slot_badge in lst:
                    lst.remove(self._slot_badge)
            self.badges.setdefault(("slot", i), []).append(self._slot_badge)
            self._slot_refresh_values()
            self._refresh_field_rows()
            self.refresh_paths()
        else:
            self._render_gather()

    def _render_slot(self):
        t = self.slot_tile
        for w in t.winfo_children():
            w.destroy()
        i = self.sel_slot
        if getattr(self, "_slot_proxy", None) is None:
            self._slot_proxy = _SlotProxy(self)
        slot = self._slot_proxy
        head = ctk.CTkFrame(t, fg_color="transparent")
        head.pack(fill="x", padx=20, pady=(12, 4))
        self._slot_head = label(head, f"Field {i + 1}", 13)
        self._slot_head.pack(side="left", padx=(0, 10))
        menu = self.option(head, slot, "field", C.FIELDS, 150,
                           command=lambda: self._field_changed(self.sel_slot))
        menu.pack(side="left")
        self._slot_menu = menu
        self._field_menu_icons(menu)
        self._slot_badge = self.add_badge(head, ("slot", i))
        self._slot_badge.pack(side="left", padx=8)
        small_button(head, "Import pattern…", lambda: self.import_patterns(self.sel_slot), width=124,
                     bg=CARD).pack(side="right")

        body = ctk.CTkFrame(t, fg_color="transparent")
        body.pack(fill="x", padx=20, pady=(4, 8))
        body.grid_columnconfigure((0, 1, 2), weight=1, uniform="s")
        # boutons de défauts, empilés à droite (comme les trois boutons de Natro : restaurer, enregistrer)
        btns = ctk.CTkFrame(body, fg_color="transparent")
        btns.grid(row=0, column=3, rowspan=3, sticky="ne", padx=(8, 0))
        small_button(btns, "Restore Natro Defaults", lambda: self._field_reset(self.sel_slot), width=176,
                     bg=CARD).pack(pady=(0, 6))
        small_button(btns, "Restore from Defaults", lambda: self._field_restore_default(self.sel_slot), width=176,
                     bg=CARD).pack(pady=(0, 6))
        small_button(btns, "Save Field Defaults", lambda: self._field_save_default(self.sel_slot), width=176,
                     bg=CARD).pack()
        refresh = lambda: self.root.after(10, self._render_fields)  # noqa: E731
        cells = [
            ("Pattern", lambda m: self.option(m, slot, "pattern", natro.PATTERNS, 170, command=refresh)),
            ("Size", lambda m: self.segmented(m, slot, "size", list(natro.SIZES), command=refresh)),
            ("Width", lambda m: self.stepper(m, slot, "width", 1, 9)),
            ("Max time (min)", lambda m: Stepper(m, slot, "gather_minutes", 1, 240, 1, int,
                                                  lambda: (self.schedule_save(), refresh()), 56)),
            ("Bag full at (%)", lambda m: Stepper(m, slot, "bag_percent", 10, 100, 5, int,
                                                   lambda: (self.schedule_save(), self._bag_note()), 56)),
            ("Return", lambda m: self.segmented(m, slot, "return_type", natro.RETURN_TYPES)),
            ("Sprinkler", lambda m: self.option(m, slot, "sprinkler_loc", natro.SPRINKLER_LOCS, 170)),
            ("Distance", lambda m: self.stepper(m, slot, "sprinkler_dist", 1, 10)),
            ("Camera", lambda m: self.segmented(m, slot, "rotate_dir", natro.ROTATE_DIRS)),
            ("Turns", lambda m: self.stepper(m, slot, "rotate_times", 1, 4)),
        ]
        keys = ["pattern", "size", "width", "gather_minutes", "bag_percent", "return_type",
                "sprinkler_loc", "sprinkler_dist", "rotate_dir", "rotate_times"]
        self._slot_ctrls = []                  # (widget, clé) : valeurs rafraîchies sur place (voir _slot_refresh_values)
        for n, (title, make) in enumerate(cells):
            cell = ctk.CTkFrame(body, fg_color="transparent")
            cell.grid(row=n // 3, column=n % 3, sticky="w", padx=(0, 12), pady=(0, 6))
            label(cell, title, 12).pack(anchor="w", pady=(0, 2))
            w = make(cell)
            w.pack(anchor="w")
            self._slot_ctrls.append((w, keys[n]))
        # dernière ligne : à côté de « Turns », les 4 interrupteurs sur 2 colonnes
        toggles = ctk.CTkFrame(body, fg_color="transparent")
        toggles.grid(row=len(cells) // 3, column=1, columnspan=2, sticky="w", pady=(0, 8))
        toggles.grid_columnconfigure((0, 1), weight=1, uniform="t")
        for n, (key, text) in enumerate([("drift_comp", "Drift compensation"), ("shiftlock", "Shift lock"),
                                         ("invert_fb", "Invert fwd/back"), ("invert_lr", "Invert left/right")]):
            sw = self.switch(toggles, slot, key, text)
            sw.grid(row=n // 2, column=n % 2, sticky="w", padx=(0, 4), pady=2)
            self._slot_ctrls.append((sw, key))
        self._bag_note()

    def _bag_note(self):
        if getattr(self, "bag_note", None) is not None:
            pct = self.cfg["field_slots"][self.sel_slot]["bag_percent"]
            self.bag_note.configure(text=f"Goes back to convert at {pct} %")

    def _draw_honey_curve(self):
        """Miel gagné depuis le début de la session : courbe lisse et dégradé en dessous."""
        c = self.honey_curve
        w, h = c.winfo_width(), c.winfo_height()
        pts = getattr(self, "_honey_pts", [])
        key = (w, h, len(pts), pts[-1] if pts else None)
        if w < 40 or h < 20 or key == getattr(self, "_honey_key", None):
            return
        self._honey_key = key
        c.delete("all")
        if len(pts) < 2:                         # rien à montrer : juste la ligne de départ
            c.create_line(0, h - 2, w, h - 2, fill=BORDER_2, width=2, dash=(3, 5))
            return
        k = 3                                    # dessiné 3x plus grand puis réduit : bords lisses
        W, H = w * k, h * k
        t0, t1 = pts[0][0], pts[-1][0]
        lo, hi = pts[0][1], max(v for _t, v in pts)
        pad = 5 * k
        xy = [((t - t0) / max(t1 - t0, 1) * (W - 2 * pad) + pad,
               H - pad - max(v - lo, 0) / max(hi - lo, 1) * (H - 2 * pad)) for t, v in pts]
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).polygon([(xy[0][0], H)] + xy + [(xy[-1][0], H)], fill=255)
        fade = Image.linear_gradient("L").resize((W, H)).point(lambda v: int((255 - v) * 0.45))
        img = Image.new("RGB", (W, H), CARD)
        img.paste(Image.new("RGB", (W, H), HONEY), (0, 0), ImageChops.multiply(mask, fade))
        d = ImageDraw.Draw(img)
        d.line(xy, fill=HONEY, width=2 * k, joint="curve")
        x, y, r = *xy[-1], 4 * k
        d.ellipse((x - r, y - r, x + r, y + r), fill=HONEY)
        self._honey_photo = ImageTk.PhotoImage(img.resize((w, h), Image.LANCZOS))
        c.create_image(0, 0, image=self._honey_photo, anchor="nw")

    def _update_honey(self):
        e = self.engine
        st = getattr(e, "stats", None) if e else None
        pts = list(st.honey) if st else []
        if len(pts) >= 2 and pts[-1][0] - pts[0][0] > 60:
            from core import report
            rate = (pts[-1][1] - pts[0][1]) / ((pts[-1][0] - pts[0][0]) / 3600)
            big, unit, gain = report.fmt(max(rate, 0)), "per hour", "+" + report.fmt(max(pts[-1][1] - pts[0][1], 0))
        else:
            pts = []
            running = e is not None and e.is_alive()
            big, unit, gain = "", ("First figure in about 2 min…" if running else "Press Start to measure it"), "—"
        # sans chiffre, la phrase prend sa place à gauche
        if bool(big) != bool(self.stat_honey.winfo_manager()):
            if big:
                self.stat_honey.pack(side="left", before=self.honey_unit)
                self.honey_unit.pack_configure(padx=(6, 0), pady=(8, 0))
            else:
                self.stat_honey.pack_forget()
                self.honey_unit.pack_configure(padx=0, pady=(2, 0))
        set_if_changed(self.stat_honey, text=big)
        set_if_changed(self.honey_unit, text=unit)
        set_if_changed(self.stat_session, text=gain)
        self._honey_pts = pts
        self._draw_honey_curve()

    def _field_menu_icons(self, menu):
        """Icône de chaque champ dans la liste déroulante."""
        if not hasattr(self, "_menu_photos"):
            self._menu_photos = {f: ImageTk.PhotoImage(field_icon(f, 22)) for f in C.FIELDS}
        try:
            dd = menu._dropdown_menu
            for idx, f in enumerate(C.FIELDS):
                dd.entryconfigure(idx, image=self._menu_photos[f], compound="left")
        except (AttributeError, tk.TclError):
            pass

    def _slot_refresh_values(self):
        """Remet à jour les contrôles du slot affiché depuis ses réglages, sans rien reconstruire
        (reconstruire la tuile à chaque changement de champ prenait plus d'une seconde)."""
        slot = self.cfg["field_slots"][self.sel_slot]
        for w, key in getattr(self, "_slot_ctrls", []):
            try:
                v = slot.get(key)
                if isinstance(w, Stepper):
                    w.var.set(w._fmt(v))
                elif isinstance(w, ctk.CTkSegmentedButton):
                    w.set(str(v))
                    if hasattr(w, "restyle"):
                        w.restyle()
                elif isinstance(w, ctk.CTkOptionMenu):
                    w.set(str(v))
                elif hasattr(w, "_nx_var"):
                    w._nx_var.set(bool(v))
                    w._nx_paint()
            except tk.TclError:
                pass
        self._bag_note()

    def _slot_changed_in_place(self, i):
        """Après un changement de champ / une restauration : la tuile reste, ses valeurs sont rafraîchies,
        la liste des champs et le badge de trajet aussi."""
        self.sel_slot = i
        self.schedule_save()
        if getattr(self, "_slot_ctrls", None):
            self._slot_refresh_values()
            self._render_fields()
            self.refresh_paths()
        else:
            self.root.after(10, self._render_gather)

    def _field_changed(self, i, old_field=None):
        # nm_FieldDefaults : le slot reçoit le défaut de son nouveau champ (celui de Natro, ou celui que
        # tu as enregistré)
        C.apply_field_change(self.cfg, i)
        self._slot_changed_in_place(i)

    def _field_reset(self, i):
        # bouton « Restore Natro Defaults » : ce slot reprend les réglages d'origine de Natro pour son champ
        C.reset_slot_to_natro(self.cfg, i)
        self._slot_changed_in_place(i)

    def _field_restore_default(self, i):
        # bouton « Restore from Defaults » (nm_FieldDefaults) : le défaut du champ (enregistré, sinon Natro)
        C.apply_field_change(self.cfg, i)
        self._slot_changed_in_place(i)

    def _field_save_default(self, i):
        # nm_SaveFieldDefault : confirmation, puis les réglages du slot deviennent le défaut du champ
        field = self.cfg["field_slots"][i]["field"]
        if not messagebox.askyesno(APP_TITLE, f"Update {field} default settings with the currently selected "
                                              f"settings?\n\nThese become the default settings when you change "
                                              f"a slot to {field}. They are also used when gathering {field} for "
                                              "Quests and Planters."):
            return
        C.save_field_default(self.cfg, i)
        self.schedule_save()
        self.log(f"{field}: saved as the field default.")

    def gather_preset(self, color):
        """Presets Blue / Red / White : remplit les trois champs (voir core/presets.py)."""
        bees = int(self.cfg.get("hive_bees", 50))
        new = presets.slots(color, bees, self.cfg.get("sprinkler_type", ""))
        names = [s["field"] for s in new]
        others = f"{' and '.join(names[1:])} {'are' if len(names) > 2 else 'is'} ready but off." if names[1:] else ""
        if messagebox.askyesno(APP_TITLE, (
                f"Use the {color.lower()} hive preset ({bees} bees)?\n\n"
                f"Field 1: {names[0]}, {new[0]['pattern']}, {new[0]['gather_minutes']} min. {others}\n\n"
                "This replaces the settings of your fields.")):
            old = self.cfg["field_slots"]
            for k in range(len(new), len(old)):          # pas assez d'abeilles pour 3 champs
                new.append({**old[k], "enabled": False})
            self.cfg["field_slots"] = new
            self.sel_slot = 0
            self.schedule_save()
            self.log(f"{color} hive preset: {', '.join(names)}.")
        self.root.after(10, self._render_gather)

    def import_patterns(self, slot_index=None):
        """Importe des patterns .ahk (communauté Natro). Depuis Gather, le champ choisi l'utilise."""
        files = filedialog.askopenfilenames(parent=self.root, title="Import Natro patterns",
                                            filetypes=[("Natro patterns", "*.ahk"), ("All files", "*")])
        ok, bad, last, rec = [], [], None, None
        for path in files or ():
            try:
                last, info = patterns.import_file(path)
                rec = patterns.recommended(path)
                ok.append(f"✔ {last}: {patterns.describe(info)}.")
            except (patterns.PatternError, OSError) as exc:
                bad.append(f"✘ {os.path.basename(path)}: {exc}.")
        if not ok and not bad:
            return
        for line in ok + bad:
            self.log("Pattern import: " + line)
        text = "\n\n".join(ok + bad)
        if slot_index is not None and len(ok) == 1:
            slots = self.cfg["field_slots"]
            if rec and messagebox.askyesno(APP_TITLE, (
                    f"{text}\n\nIts author made it for {rec['field']}. Use the author's settings in "
                    f"Field {slot_index + 1}? (No: only the pattern changes)")):
                slots[slot_index] = {**rec, "enabled": slots[slot_index]["enabled"]}
            elif not rec:
                messagebox.showinfo(APP_TITLE, f"{text}\n\nField {slot_index + 1} now uses it.")
            slots[slot_index]["pattern"] = last
            self.schedule_save()
        else:
            (messagebox.showinfo if ok else messagebox.showerror)(APP_TITLE, text)
        self._patterns_changed()

    def delete_pattern(self, name):
        users = [s for s in self.cfg["field_slots"] if s.get("pattern") == name]
        if not messagebox.askyesno(APP_TITLE, f"Delete the pattern “{name}”?" + (
                "\n\nThe fields that use it go back to Natro's pattern." if users else "")):
            return
        for s in users:
            s["pattern"] = C.field_slot_from_defaults(s["field"], True)["pattern"]
        self.schedule_save()
        try:
            patterns.delete(name)
        except OSError as exc:
            messagebox.showerror(APP_TITLE, f"Couldn't delete it: {exc}")
        self._patterns_changed()

    def _patterns_changed(self):
        natro.refresh_patterns()
        self._render_pattern_list()
        self.root.after(10, self._render_gather)

    def _render_pattern_list(self):
        box = getattr(self, "pattern_list", None)
        if box is None:
            return
        for w in box.winfo_children():
            w.destroy()
        mine = [p for p in natro.PATTERNS if natro.is_custom(p)]
        if not mine:
            label(box, "None yet.", 12).pack(anchor="w")
        for name in mine:
            row = ctk.CTkFrame(box, fg_color=CARD_2, corner_radius=R_CTRL)
            row.pack(fill="x", pady=3)
            label(row, name, 13, TEXT, True).pack(side="left", padx=14, pady=8)
            small_button(row, "Delete", lambda n=name: self.delete_pattern(n), danger=True,
                         width=72).pack(side="right", padx=8)

    # ---------------- page Ruche ----------------
    def _page_hive(self, page):
        top = ctk.CTkFrame(page, fg_color="transparent")
        top.pack(fill="x", padx=6)
        top.grid_columnconfigure((0, 1), weight=1, uniform="h")
        hive = Card(top, "Your hive")
        hive.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
        label(hive.body, "Hive slot", 13, TEXT, True).pack(anchor="w")
        label(hive.body, "1 = closest to the ramp, 6 = farthest", 11).pack(anchor="w")
        self.hive_seg = self.segmented(hive.body, self.cfg, "hive_slot", [1, 2, 3, 4, 5, 6], cast=int,
                                       width=300)
        self.hive_seg.pack(anchor="w", pady=(6, 8))
        self.switch(hive.body, self.cfg, "auto_claim_hive",
                    "Claim a free hive if I don't have one").pack(anchor="w")
        label(hive.body, "Tries this slot first, else the first free one, and saves the slot it took.",
              11).pack(anchor="w", pady=(2, 14))
        label(hive.body, "Number of bees", 13, TEXT, True).pack(anchor="w")
        self.stepper(hive.body, self.cfg, "hive_bees", 1, 50).pack(anchor="w", pady=(6, 14))
        label(hive.body, "Respawn point", 13, TEXT, True).pack(anchor="w")
        label(hive.body, "Auto = detected on screen; otherwise pick where you respawn after a reset", 11).pack(anchor="w")
        self.segmented(hive.body, self.cfg, "spawn_mode", ["auto", "hive", "spawn"]).pack(anchor="w", pady=(6, 0))

        move = Card(top, "Movement")
        move.grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
        label(move.body, "Method", 13, TEXT, True).pack(anchor="w")
        label(move.body, "Cannon = faster, needs screen detection", 11).pack(anchor="w")
        self.segmented(move.body, self.cfg, "move_method", natro.MOVE_METHODS).pack(anchor="w", pady=(6, 14))
        label(move.body, "Movement speed (Esc → stats, without boosts)", 13, TEXT, True).pack(anchor="w")
        self.stepper(move.body, self.cfg, "move_speed", 10, 100, 0.1, float, 64).pack(anchor="w", pady=(6, 8))
        self.switch(move.body, self.cfg, "speed_correction", "Adjust for speed buffs").pack(anchor="w")
        label(move.body, "Haste, bear morph, oil… are read on screen while walking, like Natro",
              11).pack(anchor="w", pady=(2, 14))
        label(move.body, "Delay between keys (ms)", 13, TEXT, True).pack(anchor="w")
        self.stepper(move.body, self.cfg, "key_delay", 0, 200, 5).pack(anchor="w", pady=(6, 0))

        gear = Card(page, "Gear and converting")
        gear.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(gear.body, fg_color="transparent")
        row.pack(fill="x")
        for title, make in [
            ("Sprinkler", lambda m: self.option(m, self.cfg, "sprinkler_type", natro.SPRINKLER_TYPES, 140)),
            ("Hive balloon", lambda m: self.segmented(m, self.cfg, "convert_balloon",
                                                          ["Never", "Gather", "Every", "Always"])),
            ("Every (min)", lambda m: self.stepper(m, self.cfg, "convert_mins", 5, 600, 5)),
        ]:
            cell = ctk.CTkFrame(row, fg_color="transparent")
            cell.pack(side="left", padx=(0, 26))
            label(cell, title, 12).pack(anchor="w", pady=(0, 4))
            make(cell).pack(anchor="w")
        sw = ctk.CTkFrame(gear.body, fg_color="transparent")
        sw.pack(fill="x", pady=(14, 0))
        tool = ctk.CTkFrame(sw, fg_color="transparent")
        tool.pack(side="left", padx=(0, 26))
        label(tool, "Collecting tool", 12).pack(side="left", padx=(0, 8))
        self.segmented(tool, self.cfg, "tool_mode", ["Click", "Hold", "Off"]).pack(side="left")
        self.switch(sw, self.cfg, "use_custom_paths", "Prefer my recorded paths",
                    command=self.refresh_paths).pack(side="left")

    # ---------------- page Collecte ----------------
    def _page_collect(self, page):
        self._collect_timers = []
        card = Card(page, "Natro collectibles", "Done between two gathers once their cooldown is over.")
        card.pack(fill="x", padx=12, pady=6)
        grid = card.body
        for c in range(2):
            grid.grid_columnconfigure(c, weight=1, uniform="c")
        items = [(c[0], c[1], c[2]) for c in natro.COLLECTS] + [(c[0], c[1], c[2]) for c in extras.OTHER]
        for i, (cid, name, cooldown) in enumerate(items):
            self._collect_tile(grid, i, 2, cid, name, cooldown)

        mm = Card(page, "Memory Match", "Like Natro: plays the Memory Match, remembering every item it "
                                        "turns over. The Night one is played when the night comes.")
        mm.pack(fill="x", padx=12, pady=6)
        grid = mm.body
        for c in range(2):
            grid.grid_columnconfigure(c, weight=1, uniform="m")
        for i, game in enumerate(("Normal", "Mega", "Extreme", "Night")):
            self._collect_tile(grid, i, 2, game.lower() + "mm", f"{game} Memory Match",
                               memorymatch.GAMES[game][0])
        self._machines_card(page)
        self._bugrun_card(page)
        self._bosses_card(page)
        self.root.after(500, self._tick_collect_timers)

        self.collect_card = Card(page, "My collectibles (recorded paths)", (
            "For something Natro doesn't handle: record the path from your hive and press E "
            "once you get there, while recording."))
        self.collect_card.pack(fill="x", padx=12, pady=6)
        self.collect_rows = ctk.CTkFrame(self.collect_card.body, fg_color="transparent", height=1)
        self.collect_rows.pack(fill="x")
        self._fill_collects()
        add = ctk.CTkFrame(self.collect_card.body, fg_color="transparent")
        add.pack(fill="x", pady=(10, 0))
        self.new_collect = ctk.CTkEntry(add, width=260, height=34, corner_radius=R_CTRL,
                                        placeholder_text="Collectible name", fg_color=CARD_2,
                                        border_color=BORDER, text_color=TEXT)
        self.new_collect.pack(side="left")
        small_button(add, "+ Add", self._add_collect, primary=True).pack(side="left", padx=8)

    def _collect_tile(self, grid, i, cols, cid, name, cooldown, note=""):
        st = self.cfg["collects"].setdefault(cid, {"enabled": False, "last": 0})
        tile = ctk.CTkFrame(grid, fg_color=CARD_2, corner_radius=16, border_width=1, border_color=BORDER)
        tile.grid(row=i // cols, column=i % cols, sticky="nsew", padx=4, pady=4)
        self.switch(tile, st, "enabled", "").pack(side="left", padx=(12, 4), pady=10)
        pic = self.game_pic(tile, name)
        if pic:
            pic.pack(side="left", padx=(4, 8))
        label(tile, name + note, 13, TEXT, True).pack(side="left")
        h = cooldown / 3600
        label(tile, (f"{h:g} h" if h >= 1 else f"{cooldown // 60} min"), 12).pack(side="right", padx=14)
        # minuteur : prêt / dans combien de temps (d'après la dernière visite de la macro)
        timer = label(tile, "", 12, TEXT, True)
        timer.pack(side="right")
        self._collect_timers.append((timer, cid, cooldown))

    def _tick_collect_timers(self):
        now = time.time()
        for lbl, cid, cooldown in self._collect_timers:
            st = self.cfg["collects"].get(cid, {})
            if not st.get("enabled"):
                txt = ""
            elif not st.get("last"):
                txt = "ready"
            else:
                left = int(st["last"] + cooldown - now)
                txt = "ready" if left <= 0 else (
                    f"in {left // 3600} h {left // 60 % 60:02d}" if left >= 3600 else f"in {left // 60 + 1} min")
            if lbl.cget("text") != txt:
                lbl.configure(text=txt, text_color=GREEN if txt == "ready" else TEXT)
        self.root.after(5000, self._tick_collect_timers)

    def _page_boost(self, page):
        boost = Card(page, "Field boosters", "Uses the booster, then goes gathering (45 min cooldown).")
        boost.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(boost.body, fg_color="transparent")
        row.pack(fill="x")
        for bid, name, _, _ in natro.BOOSTERS:
            st = self.cfg["boosters"].setdefault(bid, {"enabled": False, "last": 0})
            tile = ctk.CTkFrame(row, fg_color=CARD_2, corner_radius=16, border_width=1, border_color=BORDER)
            tile.pack(side="left", padx=4, expand=True, fill="x")
            self.switch(tile, st, "enabled", "").pack(side="left", padx=(12, 4), pady=10)
            pic = self.game_pic(tile, name)
            if pic:
                pic.pack(side="left", padx=(4, 8))
            label(tile, name, 13, TEXT, True).pack(side="left", padx=(0, 12))

    # ---------------- machines de Natro ----------------
    def _line(self, master, text, sub=""):
        row = ctk.CTkFrame(master, fg_color=CARD_2, corner_radius=16, border_width=1, border_color=BORDER)
        row.pack(fill="x", pady=3)
        box = ctk.CTkFrame(row, fg_color="transparent")
        box.pack(side="left", padx=14, pady=8)
        label(box, text, 13, TEXT, True).pack(anchor="w")
        if sub:
            label(box, sub, 11).pack(anchor="w")
        right = ctk.CTkFrame(row, fg_color="transparent")
        right.pack(side="right", padx=10, pady=6)
        return right

    def card_switch(self, card, container, key, text="On", pic=None):
        """Interrupteur principal d'une carte, en haut à droite (à côté du titre), et son image à gauche."""
        self.switch(card.head, container, key, text).pack(side="right", anchor="n", pady=4)
        if pic and card.pic is None:
            card.pic = self.game_pic(card.head, pic, 36)
            card.pic.pack(side="left", anchor="n", padx=(0, 12), before=card.head.winfo_children()[0])

    def _rotation_rows(self, master, slots, items, title):
        """Emplacements Blender / Wind Shrine, en tuiles côte à côte : objet, quantité, nombre de fois."""
        repeats = [str(i) for i in range(1, 11)] + ["Infinite"]
        grid = ctk.CTkFrame(master, fg_color="transparent")
        grid.pack(fill="x")
        for c in range(len(slots)):
            grid.grid_columnconfigure(c, weight=1, uniform="rot" + title)
        for i, slot in enumerate(slots):
            slot["repeat"] = str(slot.get("repeat", 1))
            tile = ctk.CTkFrame(grid, fg_color=CARD_2, corner_radius=16, border_width=1, border_color=BORDER)
            tile.grid(row=0, column=i, sticky="nsew", padx=4, pady=4)
            head = ctk.CTkFrame(tile, fg_color="transparent")
            head.pack(fill="x", padx=14, pady=(12, 6))
            label(head, f"{title} {i + 1}", 13, TEXT, True).pack(side="left")
            pic = ctk.CTkLabel(head, text="", width=28, height=28)
            pic.pack(side="right")

            def show(slot=slot, pic=pic):           # image de l'objet choisi (images de Natro)
                img = game_icon(machines.pretty(slot["item"]), 56) if slot["item"] != "None" else None
                if img is None and slot["item"] != "None":
                    img = game_icon(slot["item"], 56)
                pic.configure(image=ctk.CTkImage(img, size=(28, 28)) if img else None)
                pic.image = img
            show()
            self.option(tile, slot, "item", ["None"] + items, width=10, bg=CARD, command=show).pack(fill="x", padx=14)
            row = ctk.CTkFrame(tile, fg_color="transparent")
            row.pack(fill="x", padx=14, pady=(8, 12))
            label(row, "Amount", 11).pack(side="left")
            self.stepper(row, slot, "amount", 1, 1000, bg=CARD).pack(side="left", padx=(6, 12))
            label(row, "Times", 11).pack(side="left")
            self.option(row, slot, "repeat", repeats, width=90, bg=CARD).pack(side="left", padx=6)

    def _option_tile(self, grid, col, title, sub, pic=True):
        tile = ctk.CTkFrame(grid, fg_color=CARD_2, corner_radius=16, border_width=1, border_color=BORDER)
        tile.grid(row=0, column=col, sticky="nsew", padx=4, pady=4)
        head = ctk.CTkFrame(tile, fg_color="transparent")
        head.pack(anchor="w", padx=14, pady=(12, 0))
        if pic:
            self.game_pic(head, title, 24).pack(side="left", padx=(0, 8))
        label(head, title, 13, TEXT, True).pack(side="left")
        label(tile, sub, 11).pack(anchor="w", padx=14)
        body = ctk.CTkFrame(tile, fg_color="transparent")
        body.pack(fill="x", padx=14, pady=(8, 12))
        return body

    def _machines_card(self, page):
        bl = self.cfg.setdefault("blender", {"enabled": False, "rot": 0, "last_rot": 0, "claim": False})
        machines._blender_slots(bl)
        card = Card(page, "Blender", "Like Natro: crafts each slot in turn (5 min per item) and collects "
                                     "what's done. “Times” = how many rounds for that slot.")
        card.pack(fill="x", padx=12, pady=6)
        self.card_switch(card, bl, "enabled", pic="Blender")
        self._rotation_rows(card.body, bl["slots"], machines.BLENDER_ITEMS, "Slot")

        card = Card(page, "Ant Pass and Sticker Printer", "Done with the collectibles, like Natro.")
        card.pack(fill="x", padx=12, pady=6)
        grid = ctk.CTkFrame(card.body, fg_color="transparent")
        grid.pack(fill="x")
        for c in range(2):
            grid.grid_columnconfigure(c, weight=1, uniform="ap")
        ant = self.cfg.setdefault("ant", {"action": "Pass", "buy": False, "amulet": "keep"})
        b = self._option_tile(grid, 0, "Ant Pass", "Turn on the Ant Pass tile above. Challenge = plays "
                                                    "the Ant Challenge with each pass.")
        self.segmented(b, ant, "action", ["Pass", "Challenge"]).pack(anchor="w")
        row = ctk.CTkFrame(b, fg_color="transparent")
        row.pack(fill="x", pady=(8, 0))
        label(row, "Amulet", 12).pack(side="left")
        self._amulet_choice(row, "Ant").pack(side="left", padx=8)
        self.switch(b, ant, "buy", "Buy a pass when you have none").pack(anchor="w", pady=(8, 0))

        sp = self.cfg.setdefault("sticker_printer", {"enabled": False, "egg": "Basic", "last": 0})
        b = self._option_tile(grid, 1, "Sticker Printer", "Every hour, prints a sticker with this egg.")
        self.switch(b, sp, "enabled", "On").pack(anchor="w")
        row = ctk.CTkFrame(b, fg_color="transparent")
        row.pack(fill="x", pady=(8, 0))
        label(row, "Egg", 12).pack(side="left")
        self.option(row, sp, "egg", machines.PRINTER_EGGS, width=130, bg=CARD).pack(side="left", padx=8)

    def _bugrun_card(self, page):
        card = Card(page, "Bug run", (
            "Like Natro: kills the field monsters when they're back, walking from one field to the next, "
            "and picks up their tokens. Quests that ask for kills add the monster here by themselves."))
        card.pack(fill="x", padx=12, pady=6)
        grid = ctk.CTkFrame(card.body, fg_color="transparent")
        grid.pack(fill="x")
        for c in range(3):
            grid.grid_columnconfigure(c, weight=1, uniform="bug")
        br = self.cfg.setdefault("bugrun", {})
        for i, (mob, name, respawn) in enumerate(bugrun.MOBS):
            st = br.setdefault(mob, {"enabled": False, "loot": True, "last": 0})
            tile = ctk.CTkFrame(grid, fg_color=CARD_2, corner_radius=16, border_width=1, border_color=BORDER)
            tile.grid(row=i // 3, column=i % 3, sticky="nsew", padx=4, pady=4)
            self.switch(tile, st, "enabled", "").pack(side="left", padx=(12, 4), pady=10)
            self.game_pic(tile, name).pack(side="left", padx=(4, 4))
            box = ctk.CTkFrame(tile, fg_color="transparent")
            box.pack(side="left", padx=4, pady=6)
            label(box, name, 13, TEXT, True).pack(anchor="w")
            label(box, f"every {respawn // 60} min", 11).pack(anchor="w")
            self.switch(tile, st, "loot", "Loot").pack(side="right", padx=10)
        row = ctk.CTkFrame(card.body, fg_color="transparent")
        row.pack(fill="x", pady=(10, 0))
        label(row, "Monster respawn bonus (%)", 12).pack(side="left")
        self.cfg.setdefault("monster_respawn", 0)
        self.stepper(row, self.cfg, "monster_respawn", 0, 50).pack(side="left", padx=8)

        sting = self.cfg.setdefault("stinger", {"enabled": False, "daily_bonus": False, "last_killed": 0,
                                                "fields": {f[0]: True for f in night.VB_FIELDS}})
        card = Card(page, "Vicious Bee (Stinger Hunt)", (
            "Like Natro: when the night comes, hunts the Vicious Bee in the fields you pick. It opens the "
            "game chat to see the Vicious Bee messages."))
        card.pack(fill="x", padx=12, pady=6)
        self.card_switch(card, sting, "enabled", pic="Vicious Bee")
        self.switch(card.body, sting, "daily_bonus", "Daily bonus only (one kill a day)").pack(anchor="w", pady=(0, 8))
        grid = ctk.CTkFrame(card.body, fg_color="transparent")
        grid.pack(fill="x")
        for c in range(3):
            grid.grid_columnconfigure(c, weight=1, uniform="vb")
        for i, f in enumerate(night.VB_FIELDS):
            sting["fields"].setdefault(f[0], True)
            tile = ctk.CTkFrame(grid, fg_color=CARD_2, corner_radius=16, border_width=1, border_color=BORDER)
            tile.grid(row=i // 3, column=i % 3, sticky="nsew", padx=4, pady=4)
            self.switch(tile, sting["fields"], f[0], "").pack(side="left", padx=(12, 4), pady=10)
            pic = self.game_pic(tile, f[0])
            if pic:
                pic.pack(side="left", padx=(4, 8))
            label(tile, f[0], 13, TEXT, True).pack(side="left")
            if f[1]:
                label(tile, f"{f[1]}+ bees", 11).pack(side="right", padx=12)

    def _boost_extras(self, page):
        ss = self.cfg.setdefault("sticker_stack", {"enabled": False, "item": "Sticker", "auto_timer": True,
                                                   "timer": 900, "hive": False, "cub": False,
                                                   "voucher": False, "last": 0})
        card = Card(page, "Sticker Stack", "Like Natro: stacks a sticker (or tickets) for the Stack Boost.")
        card.pack(fill="x", padx=12, pady=6)
        self.card_switch(card, ss, "enabled", pic="Sticker Stack")
        grid = ctk.CTkFrame(card.body, fg_color="transparent")
        grid.pack(fill="x")
        for c in range(2):
            grid.grid_columnconfigure(c, weight=1, uniform="ss")
        b = self._option_tile(grid, 0, "What to stack", "Stickers first, then tickets if you pick both.",
                               pic=False)
        self.option(b, ss, "item", ["Sticker", "Tickets", "Sticker+Tickets"], width=170, bg=CARD).pack(anchor="w")
        for k, t in (("hive", "Hive skins too"), ("cub", "Cub skins too"), ("voucher", "Vouchers too")):
            self.switch(b, ss, k, t).pack(anchor="w", pady=(6, 0))
        b = self._option_tile(grid, 1, "When", "Auto: reads the Stack Boost time in the game.", pic=False)
        self.switch(b, ss, "auto_timer", "Auto timer").pack(anchor="w")
        row = ctk.CTkFrame(b, fg_color="transparent")
        row.pack(fill="x", pady=(8, 0))
        label(row, "Otherwise every (s)", 12).pack(side="left")
        self.stepper(row, ss, "timer", 60, 7200, 60, bg=CARD).pack(side="left", padx=8)

        sh = self.cfg.setdefault("shrine", {"enabled": False, "rot": 0, "last": 0})
        machines._shrine_slots(sh)
        card = Card(page, "Wind Shrine", "Like Natro: donates every hour, slot 1 then slot 2.")
        card.pack(fill="x", padx=12, pady=6)
        self.card_switch(card, sh, "enabled", pic="Wind Shrine")
        self._rotation_rows(card.body, sh["slots"], machines.SHRINE_ITEMS, "Donation")

        afb = self.cfg.setdefault("afb", {
            "enabled": False, "refresh": 15, "booster": True, "dice": False, "dice_slot": 2, "dice_limit": 0,
            "glitter": False, "glitter_slot": 3, "glitter_limit": 0, "hours_limit": 0, "last_boosted": 0,
            "by": "none", "stacks": 0, "dice_used": 0, "glitter_used": 0})
        card = Card(page, "Auto Field Boost", (
            "Like Natro: keeps your gathering field boosted with its free booster, then field dice and "
            "glitter from your hotbar."))
        card.pack(fill="x", padx=12, pady=6)
        self.card_switch(card, afb, "enabled", pic="Free field booster")
        grid = ctk.CTkFrame(card.body, fg_color="transparent")
        grid.pack(fill="x")
        for c in range(3):
            grid.grid_columnconfigure(c, weight=1, uniform="afb")
        b = self._option_tile(grid, 0, "Free field booster", "Blue, red or Mountain Top, for that field.")
        self.switch(b, afb, "booster", "Use it").pack(anchor="w")
        for col, (k, t) in enumerate((("dice", "Field dice"), ("glitter", "Glitter")), start=1):
            b = self._option_tile(grid, col, t, "From your hotbar.")
            self.switch(b, afb, k, "Use it").pack(anchor="w")
            for key, txt, lo, hi in ((f"{k}_slot", "Hotbar slot", 1, 7), (f"{k}_limit", "Stop after (0 = never)", 0, 999)):
                row = ctk.CTkFrame(b, fg_color="transparent")
                row.pack(fill="x", pady=(6, 0))
                label(row, txt, 12).pack(side="left")
                self.stepper(row, afb, key, lo, hi, bg=CARD).pack(side="right")
        row = ctk.CTkFrame(card.body, fg_color="transparent")
        row.pack(fill="x", pady=(10, 0))
        label(row, "Boost again after (min)", 12).pack(side="left")
        self.stepper(row, afb, "refresh", 1, 60).pack(side="left", padx=(8, 24))
        label(row, "Stop after (hours, 0 = never)", 12).pack(side="left")
        self.stepper(row, afb, "hours_limit", 0, 48).pack(side="left", padx=8)

    def _amulet_choice(self, master, kind):
        """Keep old / Best one / I choose pour la fenêtre de cette amulette."""
        from core import amulets
        amulets.mode(self.cfg, kind)                # crée le réglage (et reprend l'ancien)
        return self.segmented(master, self.cfg["amulets"], kind, amulets.MODES, labels=amulets.LABELS)

    def _bosses_card(self, page):
        card = Card(page, "Bosses", (
            "Like Natro. The macro finds bosses by their health bar, so this needs screen detection. "
            "New amulets (Ant, King Beetle, Stump Snail shell): Keep old = always keeps yours. Best one = "
            "reads both and takes the new one only if it's better on every stat; if it's unsure it leaves "
            "the window and pings you on Discord. I choose = leaves the window to you and pings you."))
        card.pack(fill="x", padx=12, pady=6)
        body = card.body
        mondo = ctk.CTkFrame(body, fg_color=CARD_2, corner_radius=16, border_width=1, border_color=BORDER)
        mondo.pack(fill="x", pady=4)
        top = ctk.CTkFrame(mondo, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(10, 4))
        pic = self.game_pic(top, "Mondo Chick")
        if pic:
            pic.pack(side="left", padx=(0, 8))
        label(top, "Mondo Chick", 13, TEXT, True).pack(side="left")
        label(top, "every hour, first 14 min · Mountain Top", 12).pack(side="right")
        row = ctk.CTkFrame(mondo, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(0, 10))
        self.segmented(row, self.cfg, "mondo", bosses.MONDO_MODES).pack(side="left")
        label(row, "Loot", 12).pack(side="left", padx=(16, 6))
        self.segmented(row, self.cfg, "mondo_loot", bosses.MONDO_LOOT).pack(side="left")
        label(mondo, "Buff = stay 2 min for the Mondo buff. Kill = fight it, then pick up the loot.",
              11).pack(anchor="w", padx=12, pady=(0, 10))

        grid = ctk.CTkFrame(body, fg_color="transparent")
        grid.pack(fill="x")
        for c in range(3):
            grid.grid_columnconfigure(c, weight=1, uniform="b")
        when = {"king_beetle": "every 24 h", "stump_snail": "every 4 days", "coco_crab": "every 36 h"}
        for i, (bid, name, _) in enumerate(bosses.BOSSES):
            st = self.cfg["bosses"].setdefault(bid, {"enabled": False, "last": 0})
            tile = ctk.CTkFrame(grid, fg_color=CARD_2, corner_radius=16, border_width=1, border_color=BORDER)
            tile.grid(row=0, column=i, sticky="nsew", padx=4, pady=4)
            line = ctk.CTkFrame(tile, fg_color="transparent")
            line.pack(fill="x", padx=(12, 8), pady=(10, 0))
            self.switch(line, st, "enabled", "").pack(side="left", padx=(0, 4))
            pic = self.game_pic(line, name)
            if pic:
                pic.pack(side="left", padx=(4, 8))
            label(line, name, 13, TEXT, True).pack(side="left")
            label(tile, when[bid], 12).pack(anchor="w", padx=14, pady=(2, 10))
            kind = {"king_beetle": "King Beetle", "stump_snail": "Shell"}.get(bid)
            if kind:
                r = ctk.CTkFrame(tile, fg_color="transparent")
                r.pack(anchor="w", padx=12, pady=(0, 10))
                label(r, "Amulet", 12).pack(side="left", padx=(0, 6))
                self._amulet_choice(r, kind).pack(side="left")
            if bid == "stump_snail":
                r = ctk.CTkFrame(tile, fg_color="transparent")
                r.pack(anchor="w", padx=12, pady=(0, 10))
                label(r, "Fight", 12).pack(side="left", padx=(0, 6))
                self.stepper(r, self.cfg, "snail_mins", 0, 240, 5, int, 48, bg=BG).pack(side="left")
                label(r, "min / try", 11).pack(side="left", padx=6)
                label(tile, "0 = until it's dead", 11).pack(anchor="w", padx=14, pady=(0, 10))

    def _page_beesmas(self, page):
        card = Card(page, "Beesmas", (
            "Like Natro: done between two gathers once their cooldown is over, only while the Beesmas "
            "event is on. The Honey Wreath is picked up on the way back to the hive (walk return)."))
        card.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(card.body, fg_color="transparent")
        row.pack(fill="x", pady=(0, 10))
        label(row, "Event", 13, TEXT, True).pack(side="left")
        self.beesmas_state = label(row, "", 12)

        self.cfg.setdefault("beesmas_mode", "Auto")
        self.segmented(row, self.cfg, "beesmas_mode", ["Auto", "On", "Off"],
                       command=self._beesmas_state_text).pack(side="left", padx=12)
        self.beesmas_state.pack(side="left", padx=6)
        grid = ctk.CTkFrame(card.body, fg_color="transparent")
        grid.pack(fill="x")
        for c in range(2):
            grid.grid_columnconfigure(c, weight=1, uniform="b")
        for i, (cid, name, cooldown, cannon) in enumerate(extras.BEESMAS):
            self._collect_tile(grid, i, 2, cid, name, cooldown, " (cannon)" if cannon else "")
        self._collect_tile(grid, len(extras.BEESMAS), 2, "wintermm", "Winter Memory Match",
                           memorymatch.GAMES["Winter"][0])

        def check():
            extras.fetch_now()
            self.q.put(("call", self._beesmas_state_text))
        threading.Thread(target=check, daemon=True).start()

    def _beesmas_state_text(self):
        mode = self.cfg.get("beesmas_mode", "Auto")
        on = extras.beesmas_active(self.cfg)
        txt = ("Beesmas is on right now (from Natro)" if on else "Beesmas isn't on right now (from Natro)") \
            if mode == "Auto" else ("Always on" if mode == "On" else "Off")
        self.beesmas_state.configure(text=txt, text_color=GREEN if on else MUTED)

    def _fill_collects(self):
        for w in self.collect_rows.winfo_children():
            w.destroy()
        for c in self.cfg["custom_collects"]:
            row = ctk.CTkFrame(self.collect_rows, fg_color=CARD_2, corner_radius=16, border_width=1, border_color=BORDER)
            row.pack(fill="x", pady=2)
            self.switch(row, c, "enabled", "").pack(side="left", padx=(12, 0), pady=8)
            label(row, c["name"], 14, TEXT, True, width=200, anchor="w").pack(side="left", padx=(8, 0))
            label(row, "Cooldown", 12).pack(side="left", padx=(10, 6))
            self.stepper(row, c, "cooldown_min", 1, 10000, 5, int, 60, bg=BG).pack(side="left")
            label(row, "min", 12).pack(side="left", padx=(6, 14))
            self.add_badge(row, ("name", c["name"])).pack(side="left")
            small_button(row, "Test", lambda n=c["name"]: self.arm_test(n), width=80, bg=BG).pack(side="right", padx=(4, 12))
            small_button(row, "Record", lambda n=c["name"]: self.arm_record(n), primary=True,
                         width=100).pack(side="right")
        self.refresh_paths()

    def _add_collect(self):
        name = self.new_collect.get().strip()
        if not name or any(c["name"] == name for c in self.cfg["custom_collects"]):
            return
        self.cfg["custom_collects"].append({"name": name, "enabled": False, "cooldown_min": 60, "last": 0})
        self.new_collect.delete(0, "end")
        self._fill_collects()
        self.schedule_save()

    # ---------------- page Quêtes ----------------
    def _page_quests(self, page):
        info = Card(page, "Repeatable quests", (
            "Like Natro: before each gather, the macro opens the quest log, reads your quests, hands in "
            "finished ones, takes new ones and gathers where the quest needs it. Needs screen "
            "detection. Red / blue / white pollen goes to a field picked from your number of bees "
            "(Hive page)."))
        info.pack(fill="x", padx=12, pady=6)
        grid = ctk.CTkFrame(page, fg_color="transparent")
        grid.pack(fill="x", padx=6, pady=4)
        for c in range(2):
            grid.grid_columnconfigure(c, weight=1, uniform="q")
        tags = {"polar": ("Pollen + monsters", MUTED), "black": ("Pollen · 1 h cooldown", MUTED),
                "bucko": ("Blue quests", "#5aa9ff"), "riley": ("Red quests", RED)}
        self.quest_labels = {}
        for i, giver in enumerate(Q.ORDER):
            st = self.cfg["quests"].setdefault(giver, {"enabled": False, "progress": "", "last": 0})
            tile = ctk.CTkFrame(grid, fg_color=CARD, corner_radius=R_TILE, border_width=1, border_color=BORDER)
            tile.grid(row=i // 2, column=i % 2, padx=6, pady=6, sticky="nsew")
            top = ctk.CTkFrame(tile, fg_color="transparent")
            top.pack(fill="x", padx=16, pady=(14, 4))
            pic = self.game_pic(top, Q.GIVERS[giver][0], 32)
            if pic:
                pic.pack(side="left", padx=(0, 10))
            label(top, Q.GIVERS[giver][0], 15, TEXT, True).pack(side="left")
            tag, color = tags[giver]
            label(top, tag, 12, color).pack(side="left", padx=10)
            self.switch(top, st, "enabled", "").pack(side="right")
            prog = ctk.CTkLabel(tile, text="", font=font(12), text_color=MUTED, justify="left",
                                anchor="w", height=96)
            prog.pack(fill="x", padx=16, pady=(0, 12))
            self.quest_labels[giver] = prog
        opts = Card(page, "Quest gathering")
        opts.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(opts.body, fg_color="transparent")
        row.pack(fill="x")
        for title, make in [
            ("Max time, fields not in Gather (min)", lambda m: self.stepper(m, self.cfg, "quest_gather_mins", 1, 60)),
            ("Return", lambda m: self.segmented(m, self.cfg, "quest_return", ["Walk", "Reset"])),
            ("Give up a field after (min)", lambda m: self.stepper(m, self.cfg, "quest_giveup_min", 0, 240, 5)),
        ]:
            cell = ctk.CTkFrame(row, fg_color="transparent")
            cell.pack(side="left", padx=(0, 26))
            label(cell, title, 12).pack(anchor="w", pady=(0, 4))
            make(cell).pack(anchor="w")
        self.switch(opts.body, self.cfg, "quest_watch",
                    "Leave the quest log open while gathering and go back as soon as it's complete"
                    ).pack(anchor="w", pady=(12, 0))
        feed_row = ctk.CTkFrame(opts.body, fg_color="transparent")
        feed_row.pack(fill="x", pady=(12, 0))
        self.switch(feed_row, self.cfg, "feed_hive_view",
                    "Feed bees through View Hive (R) → Use Item, Beesmas 2026 and later"
                    ).pack(side="left")
        small_button(feed_row, "Test: feed 1 Blueberry (F8)", self.arm_feed_test,
                     width=210).pack(side="left", padx=12)
        label(opts.body, "Monster objectives: the macro gathers in that monster's field so your bees fight it. "
                         "Give up: when a field takes longer than that in total (things that spawn at "
                         "random, like petals), the macro leaves it for 2 h and goes back to your fields. "
                         "0 = never.",
              11, justify="left", wraplength=760).pack(anchor="w", pady=(12, 0))
        self._refresh_quests()

    def _refresh_quests(self):
        for giver, lab in getattr(self, "quest_labels", {}).items():
            st = self.cfg["quests"].get(giver, {})
            text = st.get("progress") or ("Not checked yet" if st.get("enabled") else "Off")
            if lab.cget("text") != text:
                lab.configure(text=text, text_color=TEXT if st.get("enabled") else MUTED)

    # ---------------- page Planteurs ----------------
    # Même disposition que l'onglet Planters de Natro (mode Manual) : une ligne par emplacement
    # (S1, S2, S3), une colonne par cycle (Cycle #1 à #3, pages pour aller jusqu'à 9), et à droite
    # le cycle en cours de chaque emplacement, le butin et « Harvest every ».
    def _page_planters(self, page):
        pc = P.migrate(self.cfg.setdefault("planters", P.default_cfg()))
        self.planter_page_no = 0
        top = Card(page, "Planters", "")
        top.pack(fill="x", padx=12, pady=6)
        self.planter_help = label(top.body, "", 11, justify="left", wraplength=900)
        self.planter_help.pack(anchor="w")
        row = ctk.CTkFrame(top.body, fg_color="transparent")
        row.pack(fill="x", pady=(8, 0))
        label(row, "Mode", 12).pack(side="left", padx=(0, 10))
        self.segmented(row, pc, "mode", ["Off", "Manual", "Planters+"], width=280,
                       command=self._planter_mode_shown).pack(side="left")
        self.planter_state_labels = []
        self.planter_plus_box = ctk.CTkFrame(page, fg_color="transparent")
        self._page_planters_plus(self.planter_plus_box)

        body = ctk.CTkFrame(page, fg_color="transparent")
        self.planter_manual_box = body
        body.grid_columnconfigure(0, weight=13, uniform="pb")
        body.grid_columnconfigure(1, weight=5, uniform="pb")
        # --- grille des cycles
        grid_card = ctk.CTkFrame(body, fg_color=CARD, corner_radius=R_TILE, border_width=1, border_color=BORDER)
        grid_card.grid(row=0, column=0, padx=6, pady=6, sticky="nsew")
        bar = ctk.CTkFrame(grid_card, fg_color="transparent")
        bar.pack(fill="x", padx=14, pady=(12, 0))
        label(bar, "Cycles", 13, TEXT, True).pack(side="left")
        small_button(bar, "›", lambda: self._planter_page(1), width=28).pack(side="right")
        self.planter_page_label = label(bar, "", 12, TEXT)
        self.planter_page_label.pack(side="right", padx=6)
        small_button(bar, "‹", lambda: self._planter_page(-1), width=28).pack(side="right")
        self.planter_grid = ctk.CTkFrame(grid_card, fg_color="transparent")
        self.planter_grid.pack(fill="both", expand=True, padx=12, pady=(6, 12))
        # --- colonne de droite
        side = ctk.CTkFrame(body, fg_color="transparent")
        side.grid(row=0, column=1, padx=6, pady=6, sticky="nsew")
        opts = ctk.CTkFrame(side, fg_color=CARD, corner_radius=R_TILE, border_width=1, border_color=BORDER)
        opts.pack(fill="x")
        inner = ctk.CTkFrame(opts, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=12)
        label(inner, "Current cycle", 13, TEXT, True).pack(anchor="w", pady=(0, 6))
        self.planter_cycle_labels = []
        for i in range(3):
            r = ctk.CTkFrame(inner, fg_color="transparent")
            r.pack(fill="x", pady=2)
            label(r, f"Planter {i + 1}", 12, TEXT).pack(side="left")
            small_button(r, "›", lambda n=i: self._planter_cycle_step(n, 1), width=28).pack(side="right")
            lab = label(r, "", 13, HONEY, True, width=34)
            lab.pack(side="right", padx=4)
            small_button(r, "‹", lambda n=i: self._planter_cycle_step(n, -1), width=28).pack(side="right")
            self.planter_cycle_labels.append(lab)
        ctk.CTkFrame(inner, fg_color=BORDER, height=1).pack(fill="x", pady=10)
        self.switch(inner, pc, "loot", "Gather planter loot").pack(anchor="w")
        ctk.CTkFrame(inner, fg_color=BORDER, height=1).pack(fill="x", pady=10)
        hr = ctk.CTkFrame(inner, fg_color="transparent")
        hr.pack(fill="x")
        label(hr, "Harvest every", 12, TEXT).pack(side="left")
        small_button(hr, "›", lambda: self._planter_interval(1), width=28).pack(side="right")
        self.planter_interval_label = label(hr, "", 13, HONEY, True, width=70)
        self.planter_interval_label.pack(side="right", padx=4)
        small_button(hr, "‹", lambda: self._planter_interval(-1), width=28).pack(side="right")
        label(inner, "For « Timed » cycles.", 11).pack(anchor="w", pady=(4, 0))
        # --- ce qui est posé maintenant
        now = ctk.CTkFrame(side, fg_color=CARD, corner_radius=R_TILE, border_width=1, border_color=BORDER)
        now.pack(fill="x", pady=(12, 0))
        inner = ctk.CTkFrame(now, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=12)
        label(inner, "Planted now", 13, TEXT, True).pack(anchor="w", pady=(0, 6))
        self._planted_now(inner)
        self._planter_build_grid()
        self._planter_mode_shown()
        self._refresh_planters()

    def _planted_now(self, inner):
        """Liste « Planted now » (utilisée par les deux modes)."""
        for i in range(3):
            r = ctk.CTkFrame(inner, fg_color=CARD_2, corner_radius=12)
            r.pack(fill="x", pady=3)
            pic = ctk.CTkLabel(r, text="")
            pic.pack(side="left", padx=(8, 6), pady=6)
            lab = ctk.CTkLabel(r, text="", font=font(11), text_color=MUTED, justify="left", anchor="w")
            lab.pack(side="left", fill="x", expand=True)
            b = ctk.CTkFrame(inner, fg_color="transparent")
            b.pack(fill="x", pady=(0, 4))
            small_button(b, "Harvest next", lambda n=i: self._planter_action(n, "harvest"),
                         width=96).pack(side="left")
            small_button(b, "Forget", lambda n=i: self._planter_action(n, "forget"), danger=True,
                         width=64).pack(side="left", padx=6)
            self.planter_state_labels.append((lab, pic))

    _PLANTER_HELP = {
        "Off": "Planters are off. Manual: you choose each planter and field, like Natro's manual "
               "planters. Planters+: Natrux chooses them from your nectars, like Natro's Planters+.",
        "Manual": "Like Natro's manual planters. The game lets you place 3 planters at once: one line "
                  "per planter. Natrux takes them from your inventory (no hotbar needed) and places them "
                  "on the field. Each line goes through its cycles in order: when its planter is "
                  "harvested, the next cycle's planter is placed. Only cycle #1 is needed. Full = "
                  "harvested when full grown, Timed = after « Harvest every ». Needs screen detection.",
        "Planters+": "Like Natro's Planters+: Natrux reads your nectars on their buff icons and places "
                     "planters for the ones under their minimum, in priority order; once they're all at "
                     "their minimum, it tops up the lowest. It rotates between the allowed fields of that "
                     "nectar and takes the best allowed planter for the field (Natro's tables). Planters "
                     "come from your inventory. Needs screen detection.",
    }

    def _planter_mode_shown(self):
        mode = self.cfg["planters"].get("mode", "Off")
        self.planter_help.configure(text=self._PLANTER_HELP.get(mode, ""))
        for box, want in ((self.planter_manual_box, mode == "Manual"), (self.planter_plus_box, mode == "Planters+")):
            if want and not box.winfo_ismapped():
                box.pack(fill="x", padx=6, pady=0)
            elif not want and box.winfo_ismapped():
                box.pack_forget()
        if mode == "Off":                        # rien d'autre que le choix du mode
            for box in (self.planter_manual_box, self.planter_plus_box):
                box.pack_forget()

    # --- Planters+ (même disposition que Natro : priorités, planteurs, champs, récolte)
    def _page_planters_plus(self, box):
        pc = self.cfg["planters"]
        c = P.plus_cfg(pc)
        box.grid_columnconfigure(0, weight=5, uniform="pp")
        box.grid_columnconfigure(1, weight=4, uniform="pp")
        box.grid_columnconfigure(2, weight=5, uniform="pp")

        def tile(col, title, row=0, colspan=1):
            t = ctk.CTkFrame(box, fg_color=CARD, corner_radius=R_TILE, border_width=1, border_color=BORDER)
            t.grid(row=row, column=col, columnspan=colspan, padx=6, pady=6, sticky="nsew")
            inner = ctk.CTkFrame(t, fg_color="transparent")
            inner.pack(fill="both", expand=True, padx=14, pady=12)
            label(inner, title, 13, TEXT, True).pack(anchor="w", pady=(0, 8))
            return inner

        # nectars
        nt = tile(0, "Nectar priority")
        pr = ctk.CTkFrame(nt, fg_color="transparent")
        pr.pack(fill="x", pady=(0, 6))
        label(pr, "Preset", 12, TEXT).pack(side="left")
        small_button(pr, "›", lambda: self._plus_preset(1), width=28).pack(side="right")
        self.plus_preset_label = label(pr, "", 13, HONEY, True, width=70)
        self.plus_preset_label.pack(side="right", padx=4)
        small_button(pr, "‹", lambda: self._plus_preset(-1), width=28).pack(side="right")
        head = ctk.CTkFrame(nt, fg_color="transparent")
        head.pack(fill="x")
        label(head, "Min %", 11).pack(side="right", padx=(0, 30))
        self.plus_rows = []
        for k in range(5):
            r = ctk.CTkFrame(nt, fg_color=CARD_2, corner_radius=12)
            r.pack(fill="x", pady=3)
            label(r, f"{k + 1}", 12, MUTED, True, width=18).pack(side="left", padx=(10, 2))
            small_button(r, "‹", lambda n=k: self._plus_priority(n, -1), width=26).pack(side="left", pady=5)
            name = label(r, "", 12, TEXT, True, width=96)
            name.pack(side="left", padx=2)
            small_button(r, "›", lambda n=k: self._plus_priority(n, 1), width=26).pack(side="left")
            holder = {"v": int(c["min"][k])}

            def changed_min(n=k, h=holder):
                P.plus_cfg(self.cfg["planters"])["min"][n] = int(h["v"])
                self._plus_custom()
            st = Stepper(r, holder, "v", 10, 90, 10, int, lambda f=changed_min: (f(), self.schedule_save()),
                         40, bg=CARD)
            st.pack(side="right", padx=6, pady=4)
            self.plus_rows.append((name, st, holder))
        label(nt, "Natrux places planters for nectars under their minimum first, in this order.",
              11, justify="left", wraplength=330).pack(anchor="w", pady=(6, 0))

        # planteurs
        pt = tile(1, "Allowed planters")
        self.plus_planter_vars = {}
        for pid in P.PLANTER_ORDER:
            r = ctk.CTkFrame(pt, fg_color="transparent")
            r.pack(fill="x", pady=1)
            img = game_icon(pid, 40)
            if img is not None:
                ctk.CTkLabel(r, text="", image=ctk.CTkImage(img, size=(20, 20))).pack(side="left", padx=(0, 6))
            var = tk.BooleanVar(value=bool(c["planters"].get(pid)))

            def toggled(p_=pid, v=var):
                P.plus_cfg(self.cfg["planters"])["planters"][p_] = bool(v.get())
                self.schedule_save()
            self._checkbox(r, P.name_of(pid), var, toggled).pack(side="left")
            self.plus_planter_vars[pid] = var
        mr = ctk.CTkFrame(pt, fg_color="transparent")
        mr.pack(fill="x", pady=(10, 0))
        label(mr, "Max planters", 12, TEXT).pack(side="left")
        self.stepper(mr, c, "max", 0, 3, 1, int, 34).pack(side="right")

        # champs
        ft = tile(2, "Allowed fields")
        self.plus_field_vars = {}
        zones = ctk.CTkFrame(ft, fg_color="transparent")
        zones.pack(fill="x")
        zones.grid_columnconfigure(0, weight=1, uniform="z")
        zones.grid_columnconfigure(1, weight=1, uniform="z")
        for zi, (zone, fields) in enumerate(P.FIELD_ZONES):
            col = ctk.CTkFrame(zones, fg_color="transparent")
            col.grid(row=zi % 3, column=zi // 3, sticky="nw", padx=(0, 8), pady=(0, 6))
            label(col, zone, 10, MUTED).pack(anchor="w")
            for f in fields:
                var = tk.BooleanVar(value=bool(c["fields"].get(f)))

                def toggled(f_=f, v=var):
                    P.plus_cfg(self.cfg["planters"])["fields"][f_] = bool(v.get())
                    self._plus_custom()
                    self.schedule_save()
                short = P.NECTAR_SHORT[P.NECTAR[f]]
                self._checkbox(col, f"{f} ({short})", var, toggled).pack(anchor="w", pady=1)
                self.plus_field_vars[f] = var

        # récolte + ce qui est posé
        ht = tile(0, "Harvest", row=1)
        self.segmented(ht, c, "harvest", P.PLUS_HARVEST, command=self._plus_harvest_shown).pack(anchor="w")
        self.plus_interval_row = ctk.CTkFrame(ht, fg_color="transparent")
        label(self.plus_interval_row, "Every", 12, TEXT).pack(side="left")
        self.stepper(self.plus_interval_row, c, "interval", 1, 24, 1, int, 34).pack(side="left", padx=8)
        label(self.plus_interval_row, "hours", 12, TEXT).pack(side="left")
        self.plus_harvest_help = label(ht, "", 11, justify="left", wraplength=330)
        self.plus_harvest_help.pack(anchor="w", pady=(6, 0))
        self.switch(ht, pc, "loot", "Gather planter loot").pack(anchor="w", pady=(10, 0))
        now = tile(1, "Planted now", row=1, colspan=2)
        self._planted_now(now)
        self._plus_refresh_controls()
        self._plus_harvest_shown()

    def _checkbox(self, master, text, var, command):
        return ctk.CTkCheckBox(master, text=text, variable=var, command=command, font=font(12),
                               text_color=TEXT, fg_color=HONEY, hover_color=HONEY, border_color=BORDER_2,
                               checkmark_color=ON_HONEY,
                               checkbox_width=18, checkbox_height=18, corner_radius=5, border_width=2)

    def _plus_harvest_shown(self):
        c = P.plus_cfg(self.cfg["planters"])
        mode = c.get("harvest", "Every")
        if mode == "Every":
            self.plus_interval_row.pack(anchor="w", pady=(8, 0), before=self.plus_harvest_help)
        else:
            self.plus_interval_row.pack_forget()
        self.plus_harvest_help.configure(text={
            "Every": "Harvested after that many hours (or when full grown, if sooner).",
            "Auto": "Natro's automatic interval: harvests when the nectar is filled, earlier if a nectar "
                    "is about to overflow.",
            "Full grown": "Harvested when the planter is full grown (Natro's grow times).",
        }.get(mode, ""))

    def _plus_custom(self):
        c = P.plus_cfg(self.cfg["planters"])
        if c.get("preset") != "Custom":
            c["preset"] = "Custom"
            self.plus_preset_label.configure(text="Custom")
        self.schedule_save()

    def _plus_preset(self, d):
        c = P.plus_cfg(self.cfg["planters"])
        names = P.PRESET_NAMES
        i = names.index(c.get("preset")) if c.get("preset") in names else 0
        P.apply_preset(c, names[(i + d) % len(names)])
        self.schedule_save()
        self._plus_refresh_controls()

    def _plus_priority(self, k, d):
        """nm_NectarPriority : chaque ligne passe en revue les nectars pas déjà au-dessus ; « None »
        arrête la liste."""
        c = P.plus_cfg(self.cfg["planters"])
        pr = c["priority"]
        if k > 0 and pr[k - 1] == "None":
            return
        opts = ["None"] + [n for n in P.NECTARS if n not in pr[:k]]
        cur = opts.index(pr[k]) if pr[k] in opts else 0
        pr[k] = opts[(cur + d) % len(opts)]
        for j in range(k + 1, 5):                      # lignes suivantes : sans doublon, None après None
            if pr[j - 1] == "None":
                pr[j] = "None"
            elif pr[j] in pr[:j] or pr[j] == "None":
                pr[j] = next((n for n in P.NECTARS if n not in pr[:j]), "None")
        self._plus_custom()
        self._plus_refresh_controls()

    def _plus_refresh_controls(self):
        c = P.plus_cfg(self.cfg["planters"])
        self.plus_preset_label.configure(text=c.get("preset", "Custom"))
        colors = {"Comforting": "#7E9EB3", "Motivating": "#937DB3", "Satisfying": "#C9A3B8",
                  "Refreshing": "#78B375", "Invigorating": "#D0675D"}
        for k, (name, st, holder) in enumerate(self.plus_rows):
            n = c["priority"][k]
            name.configure(text=n, text_color=colors.get(n, MUTED))
            holder["v"] = int(c["min"][k])
            st.var.set(str(holder["v"]))
        for pid, v in self.plus_planter_vars.items():
            v.set(bool(c["planters"].get(pid)))
        for f, v in self.plus_field_vars.items():
            v.set(bool(c["fields"].get(f)))

    def _planter_cycle(self, i, k):
        """Cycle n° k (0 à 8) de l'emplacement i, créé vide au besoin."""
        cycles = self.cfg["planters"]["slots"][i].setdefault("cycles", [])
        while len(cycles) <= k:
            cycles.append({"planter": "", "field": "", "harvest": "Full"})
        c = cycles[k]
        c.setdefault("harvest", "Full")
        return c

    @staticmethod
    def _cycle_ok(c):
        return bool(c and P.pid_of(c.get("planter", "")) in P.PLANTERS.values() and c.get("field") in P.NECTAR)

    def _planter_build_grid(self):
        g = self.planter_grid
        for w in g.winfo_children():
            w.destroy()
        pg = self.planter_page_no
        for col in range(4):
            g.grid_columnconfigure(col, weight=0 if col == 0 else 1, uniform=None if col == 0 else "pc")
        self.planter_page_label.configure(text=f"Page {pg + 1} / 3")
        for col in range(3):
            label(g, f"Cycle #{pg * 3 + col + 1}", 13, TEXT, True).grid(row=0, column=col + 1, pady=(0, 6))
        slots = self.cfg["planters"]["slots"]
        for i in range(3):
            name = ctk.CTkFrame(g, fg_color="transparent")
            name.grid(row=i + 1, column=0, sticky="nw", padx=(0, 8), pady=4)
            ctk.CTkLabel(name, text=f"{i + 1}", width=34, height=34, corner_radius=10,
                         fg_color=HONEY_DARK, text_color=HONEY, font=font(14, True)).pack(anchor="w", pady=(8, 0))
            label(name, "Planter", 10, MUTED).pack(anchor="w", pady=(2, 0))
            cycles = slots[i].get("cycles", [])
            for col in range(3):
                k = pg * 3 + col
                prev_ok = k == 0 or (k - 1 < len(cycles) and self._cycle_ok(cycles[k - 1])
                                     and all(self._cycle_ok(c) for c in cycles[:k]))
                c = cycles[k] if k < len(cycles) else {"planter": "", "field": "", "harvest": "Full"}
                cell = ctk.CTkFrame(g, fg_color=CARD_2, corner_radius=12, border_width=1,
                                    border_color=HONEY if self._planter_is_next(i, k) else BORDER)
                cell.grid(row=i + 1, column=col + 1, padx=4, pady=4, sticky="nsew")
                self._planter_cell(cell, i, k, c, prev_ok)

    def _planter_is_next(self, i, k):
        pc = self.cfg["planters"]
        n = sum(1 for _ in self._valid_cycles(i))
        return n > 1 and pc.get("next", [0, 0, 0])[i] % n == k

    def _valid_cycles(self, i):
        for c in self.cfg["planters"]["slots"][i].get("cycles", [])[:P.MAX_CYCLES]:
            if not self._cycle_ok(c):
                return
            yield c

    def _planter_cell(self, cell, i, k, c, enabled):
        state = "normal" if enabled else "disabled"
        holder = {"planter": c.get("planter") or "None", "field": c.get("field") or "None",
                  "harvest": c.get("harvest", "Full")}

        def changed(key):
            def go():
                cy = self._planter_cycle(i, k)
                v = holder[key]
                cy[key] = "" if v == "None" else v
                if key == "planter" and cy["planter"] and not cy.get("field"):
                    used = {x.get("field") for s in self.cfg["planters"]["slots"] for x in s.get("cycles", [])}
                    cy["field"] = next((f for f in P.FIELDS if f not in used), "")
                self.schedule_save()
                self.root.after(10, self._planter_build_grid)
            return go
        pic = ctk.CTkLabel(cell, text="")
        pid = P.pid_of(holder["planter"])
        img = game_icon(pid, 48) if pid in P.PLANTERS.values() else None
        if img is not None:
            pic.configure(image=ctk.CTkImage(img, size=(24, 24)))
            pic.place(relx=1.0, x=-8, y=8, anchor="ne")
        for key, values in (("planter", ["None"] + P.PLANTER_NAMES), ("field", ["None"] + P.FIELDS)):
            m = self.option(cell, holder, key, values, width=100, command=changed(key), bg=CARD)
            m.configure(dynamic_resizing=False, state=state)
            m.pack(fill="x", padx=(8, 40) if key == "planter" else 8, pady=(8 if key == "planter" else 4, 0))
        seg = self.segmented(cell, holder, "harvest", ["Full", "Timed"], command=changed("harvest"))
        seg.configure(state=state, height=28)
        seg.pack(fill="x", padx=8, pady=(6, 4))
        tip = ""
        if self._cycle_ok(c):
            f, p_ = c["field"], P.pid_of(c["planter"])
            nb, sb, h = P.grow_table().get(f, {}).get(p_, (1, 1, 0))
            tip = f"{P.hours_text(h)} · nectar ×{nb:g} · ×{sb:g}"
            best = P.best_for(f)
            if best and best[0] != p_:
                tip += f"\nBest here: {P.name_of(best[0])}"
        elif not enabled:
            tip = "Fill the cycle before"
        label(cell, tip, 10, MUTED, justify="left").pack(anchor="w", padx=10, pady=(0, 6))

    def _planter_page(self, d):
        self.planter_page_no = (self.planter_page_no + d) % 3
        self._planter_build_grid()

    def _planter_cycle_step(self, i, d):
        n = sum(1 for _ in self._valid_cycles(i))
        if not n:
            return
        nxt = self.cfg["planters"].setdefault("next", [0, 0, 0])
        nxt[i] = (nxt[i] + d) % n
        self.schedule_save()
        self._planter_build_grid()
        self._refresh_planters()

    def _planter_interval(self, d):
        pc = self.cfg["planters"]
        vals = P.INTERVALS
        cur = vals.index(pc.get("harvest_every")) if pc.get("harvest_every") in vals else 2
        pc["harvest_every"] = vals[min(max(cur + d, 0), len(vals) - 1)]
        self.schedule_save()
        self._refresh_planters()

    def _planter_action(self, i, what):
        st = self.cfg.get("planters_state") or [None] * 3
        if i >= len(st) or not st[i]:
            return
        if what == "harvest":
            P.harvest_now(self.cfg, i)
            self.log(f"Planters: planter {i + 1} will be harvested at the next planter check.")
        else:
            P.forget(self.cfg, i)
            self.log(f"Planters: planter {i + 1} forgotten (Natrux thinks it isn't placed now).")
        self.schedule_save()
        self._refresh_planters()

    def _refresh_planters(self):
        labs = getattr(self, "planter_state_labels", None)
        if not labs:
            return
        pc = self.cfg.get("planters", {})
        for i, lab in enumerate(getattr(self, "planter_cycle_labels", [])):
            n = sum(1 for _ in self._valid_cycles(i))
            t = f"{pc.get('next', [0, 0, 0])[i] % n + 1}" if n else "–"
            if lab.cget("text") != t:
                lab.configure(text=t)
        iv = getattr(self, "planter_interval_label", None)
        if iv is not None and iv.cget("text") != pc.get("harvest_every", "2 hours"):
            iv.configure(text=pc.get("harvest_every", "2 hours"))
        st = (self.cfg.get("planters_state") or []) + [None, None, None]
        now = time.time()
        if not hasattr(self, "_planter_pics"):
            self._planter_pics = {}
        for j, (lab, pic) in enumerate(labs):
            i = j % 3
            s = st[i]
            if not s:
                text, color, key = f"Planter {i + 1}: none placed", MUTED, None
            else:
                left = s.get("ready_at", 0) - now
                when = "ready" if left <= 0 else f"{int(left // 3600)} h {int(left % 3600 // 60):02d}"
                kind = "Full" if s.get("full", True) else ("Auto" if s.get("plus") and
                                                          self.cfg["planters"].get("plus", {}).get("harvest") == "Auto"
                                                          else "Timed")
                nect = P.NECTAR_SHORT.get(s.get("nectar") or P.NECTAR.get(s["field"], ""), "")
                text = f"{P.name_of(s['planter'])} · {s['field']} ({nect})\n{kind} · {when}"
                color, key = (GREEN if left <= 0 else TEXT), s["planter"]
            if lab.cget("text") != text:
                lab.configure(text=text, text_color=color)
            if getattr(pic, "_key", "?") != key:
                pic._key = key
                img = (game_icon("Unknown", 64) or badge_icon("Planters", 64)) if key is None else (
                    game_icon(key, 64) or badge_icon(key, 64))
                ph = self._planter_pics.setdefault(key, ctk.CTkImage(img, size=(28, 28)))
                pic.configure(image=ph)

    # ---------------- page Objets ----------------
    def _page_hotbar(self, page):
        card = Card(page, "Hotbar", (
            "Enabled slots are used while gathering (boosts, Glitter, etc.). "
            "Slot 1 is reserved for the sprinkler."))
        card.pack(fill="x", padx=12, pady=6)
        grid = card.body
        for i, item in enumerate(self.cfg["hotbar"]):
            tile = ctk.CTkFrame(grid, fg_color=CARD_2, corner_radius=16, border_width=1, border_color=BORDER)
            tile.grid(row=i // 3, column=i % 3, padx=6, pady=6, sticky="nsew")
            grid.grid_columnconfigure(i % 3, weight=1, uniform="h")
            top = ctk.CTkFrame(tile, fg_color="transparent")
            top.pack(fill="x", padx=14, pady=(12, 6))
            ctk.CTkLabel(top, text=str(item["slot"]), width=30, height=30, corner_radius=9,
                         fg_color=HONEY_DARK, text_color=HONEY, font=font(14, True)).pack(side="left")
            label(top, f"Slot {item['slot']}", 14, TEXT, True).pack(side="left", padx=10)
            self.switch(top, item, "enabled", "").pack(side="right")
            bottom = ctk.CTkFrame(tile, fg_color="transparent")
            bottom.pack(fill="x", padx=14, pady=(0, 14))
            label(bottom, "Every", 12).pack(side="left", padx=(0, 8))
            self.stepper(bottom, item, "interval_s", 5, 36000, 5, int, 60, bg=BG).pack(side="left")
            label(bottom, "s", 12).pack(side="left", padx=6)

    # ---------------- page Trajets ----------------
    def _page_paths(self, page):
        com = Card(page, "Community patterns", (
            "Use gather patterns made by the Natro Macro community (.ahk files). Each file is checked and "
            "tried without touching the game first, and can only press game keys. They then show in the "
            "Pattern list of Gather."))
        com.pack(fill="x", padx=12, pady=6)
        self.pattern_list = ctk.CTkFrame(com.body, fg_color="transparent")
        self.pattern_list.pack(fill="x", pady=(0, 10))
        self._render_pattern_list()
        row = ctk.CTkFrame(com.body, fg_color="transparent")
        row.pack(fill="x")
        small_button(row, "Import patterns…", self.import_patterns, primary=True, width=150).pack(side="left")
        small_button(row, "Find patterns", lambda: webbrowser.open(
            "https://github.com/NatroTeam/Paths-Patterns/tree/main/patterns/custom"), width=120
        ).pack(side="left", padx=8)
        info = Card(page, "Built-in Natro paths", (
            "Every field already has its Natro paths (there and back): nothing to record. "
            "“Test” resets, goes to the field, then comes back to the hive (F8 in Roblox). "
            "If a path fails for you, record your own: it will be used instead "
            "(click “Record”, F8 in Roblox, walk to the field, F9)."))
        info.pack(fill="x", padx=12, pady=6)
        grid = ctk.CTkFrame(page, fg_color="transparent")
        grid.pack(fill="x", padx=6, pady=4)
        cols = 2                                  # dans Settings : deux colonnes, les boutons tiennent
        for i in range(cols):
            grid.grid_columnconfigure(i, weight=1, uniform="p")
        for i, name in enumerate(C.FIELDS):
            tile = ctk.CTkFrame(grid, fg_color=CARD, corner_radius=R_TILE, border_width=1, border_color=BORDER)
            tile.grid(row=i // cols, column=i % cols, padx=6, pady=6, sticky="nsew")
            top = ctk.CTkFrame(tile, fg_color="transparent")
            top.pack(fill="x", padx=14, pady=(12, 8))
            ctk.CTkLabel(top, text="", image=ctk.CTkImage(field_icon(name, 96), size=(26, 26))
                         ).pack(side="left", padx=(0, 8))
            label(top, name, 14, TEXT, True).pack(side="left")
            b = self.add_badge(top, ("custom", name))
            b.pack(side="right")
            btns = ctk.CTkFrame(tile, fg_color="transparent")
            btns.pack(fill="x", padx=14, pady=(0, 12))
            small_button(btns, "Test", lambda n=name: self.arm_field_test(n), primary=True,
                         width=76).pack(side="left")
            small_button(btns, "Record", lambda n=name: self.arm_record(n), width=104).pack(side="left", padx=6)
            small_button(btns, "Delete", lambda n=name: self.delete_path(n), danger=True,
                         width=64).pack(side="left")

    # ---------------- page Détection ----------------
    def _page_calib(self, page):
        test = Card(page, "Test detection", (
            "The macro reads the screen like Natro (hive, Make Honey button, cannon, bag). Click “Test”, "
            "then switch to Roblox: 5 s later it analyzes the screen and shows what it sees."))
        test.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(test.body, fg_color="transparent")
        row.pack(fill="x")
        small_button(row, "Test (5 s)", self.vision_test, primary=True, width=130).pack(side="left")
        self.switch(row, self.cfg, "vision_enabled", "Detection enabled").pack(side="left", padx=20)
        self.vision_info = label(test.body, "", 12, justify="left", anchor="w")
        self.vision_info.pack(fill="x", pady=(10, 0))

        zone = Card(page, "Game area", (
            "Default: the whole screen (put Sober in fullscreen with F11). With several screens or in "
            "windowed mode, click “Pick”, then the top-left and bottom-right corners of the game image."))
        zone.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(zone.body, fg_color="transparent")
        row.pack(fill="x")
        small_button(row, "Pick (5 s)", self.pick_region, width=130).pack(side="left")
        small_button(row, "Full screen", self.reset_region, width=110).pack(side="left", padx=8)
        self.region_info = label(row, "", 12)
        self.region_info.pack(side="left", padx=12)

        bag = Card(page, "Bag reading", (
            "Natro = bag bar color (like Natro). Calibrated = you show the bar yourself "
            "(if the Natro method gives wrong %)."))
        bag.pack(fill="x", padx=12, pady=6)
        self.segmented(bag.body, self.cfg, "bag_method", ["natro", "calibrated", "off"],
                       labels={"natro": "Natro", "calibrated": "Calibrated", "off": "Off"}).pack(anchor="w")
        steps = ctk.CTkFrame(bag.body, fg_color="transparent")
        steps.pack(fill="x", pady=(12, 0))
        small_button(steps, "1. Locate the bar (5 s)", self.calib_capture, width=190).pack(side="left")
        small_button(steps, "2. Empty bag: reference (5 s)", self.calib_empty, width=210).pack(side="left", padx=6)
        small_button(steps, "3. Check (5 s)", self.calib_test, width=130).pack(side="left")
        self.calib_info = label(bag.body, "", 12)
        self.calib_info.pack(anchor="w", pady=(8, 0))

        blind = Card(page, "Without detection (blind mode)", (
            "If capture doesn't work, the macro uses fixed timings. After a reset, the camera "
            "must face away from your hive: if it doesn't, set 4 rotations."))
        blind.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(blind.body, fg_color="transparent")
        row.pack(fill="x")
        for title, make in [
            ("Rotations after reset", lambda m: self.segmented(m, self.cfg, "blind_reset_rotation",
                                                                [0, 2, 4, 6], cast=int)),
            ("Convert time (s)", lambda m: self.stepper(m, self.cfg, "convert_blind_s", 5, 900, 5)),
        ]:
            cell = ctk.CTkFrame(row, fg_color="transparent")
            cell.pack(side="left", padx=(0, 26))
            label(cell, title, 12).pack(anchor="w", pady=(0, 4))
            make(cell).pack(anchor="w")
        small_button(row, "Test a reset (F8)", self.arm_reset_test, width=170).pack(side="left", pady=(18, 0))
        self._update_calib_info()

    def _update_calib_info(self):
        b = self.cfg["bag"]
        parts = ["Bar set" if b["p1"] else "Bar not set",
                 "empty reference OK" if b["empty_ref"] else "no empty reference",
                 f"capture: {self.make_screen().backend}"]
        self.calib_info.configure(text=" · ".join(parts))
        reg = self.cfg.get("game_region")
        self.region_info.configure(text=f"Area: {reg[0]},{reg[1]} → {reg[2]},{reg[3]}" if reg else "Area: whole screen")

    def vision_test(self):
        def done(img, backend):
            self.status("Ready")
            if img is None:
                self.vision_info.configure(text=f"Capture failed ({backend.backend}): {backend.last_error}")
                return
            v = Vision(self.cfg, backend)
            f = v.array(img)
            lat = getattr(self, "_grab_lat", 0)
            try:
                img.save(os.path.join(C.SETTINGS_DIR, "last_capture.png"))
            except OSError:
                pass
            if f is None:
                self.vision_info.configure(text="Analysis failed (numpy missing?).")
                return
            yes = lambda b: "yes" if b else "no"   # noqa: E731
            bag = v.bag_natro(f)
            txt = (f"Capture {backend.backend}: {f.shape[1]}x{f.shape[0]} in {lat:.2f} s · top offset {v.oy(f)} px\n"
                   f"Hive visible: {yes(v.hive_visible(f))} · Make Honey button: {yes(v.make_honey(f))} · "
                   f"E button: {yes(v.e_prompt(f))} · Cannon: {yes(v.cannon(f))} · "
                   f"Bag (Natro method): {bag if bag is not None else '?'} %")
            self.vision_info.configure(text=txt)
            self.log(txt.replace("\n", " · "))
        self._delayed_grab(done)

    def pick_region(self):
        def done(img, backend):
            self.status("Ready")
            if img is None:
                messagebox.showerror(APP_TITLE, f"Capture failed: {backend.last_error}")
                return

            def save(pts):
                (x1, y1), (x2, y2) = pts
                self.cfg["game_region"] = [min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)]
                self.save_now()
                self._update_calib_info()
                self.log("Game area saved.")
            self._pick_points(img, save, "Click the TOP-LEFT corner, then the BOTTOM-RIGHT corner of the game")
        self.cfg_region_backup = self.cfg.get("game_region")
        self._delayed_grab(done, raw=True)

    def reset_region(self):
        self.cfg["game_region"] = None
        self.save_now()
        self._update_calib_info()

    def _delayed_grab(self, then, delay=5, raw=False):
        backend = self.make_screen()
        if not backend.available():
            messagebox.showwarning(APP_TITLE, "No screenshot tool found (see Settings).")
            return
        self.status(f"Capturing in {delay} s… switch to Roblox")
        region = None if raw else self.cfg.get("game_region")

        def worker():
            time.sleep(delay)
            t0 = time.monotonic()
            img = backend.grab()
            self._grab_lat = time.monotonic() - t0
            if img is not None and region:
                img = img.crop(tuple(region))
            self.q.put(("call", lambda: then(img, backend)))
        threading.Thread(target=worker, daemon=True).start()

    def calib_capture(self):
        def done(img, backend):
            self.status("Ready")
            if img is None:
                messagebox.showerror(APP_TITLE, f"Capture failed ({backend.backend}): {backend.last_error}")
                return

            def save(pts):
                self.cfg["bag"]["p1"], self.cfg["bag"]["p2"] = pts
                self.cfg["bag"]["empty_ref"] = None
                self.save_now()
                self._update_calib_info()
                self.log("Bag bar set. Now do step 2 (empty bag).")
            self._pick_points(img, save, "Click the LEFT end, then the RIGHT end of the bag bar")
        self._delayed_grab(done)

    def _pick_points(self, img, on_done, title):
        win = ctk.CTkToplevel(self.root, fg_color=BG)
        win.title(title)
        sw, sh = self.root.winfo_screenwidth() * 0.9, self.root.winfo_screenheight() * 0.8
        scale = min(sw / img.width, sh / img.height, 1.0)
        shown = img.resize((int(img.width * scale), int(img.height * scale)))
        photo = ImageTk.PhotoImage(shown)
        label(win, title, 14, TEXT, True).pack(pady=8)
        cv = tk.Canvas(win, width=shown.width, height=shown.height, cursor="crosshair",
                       highlightthickness=0, bg=BG)
        cv.pack(padx=10, pady=(0, 10))
        cv.create_image(0, 0, image=photo, anchor="nw")
        cv.image = photo
        pts = []

        def click(ev):
            pts.append([round(ev.x / scale), round(ev.y / scale)])
            cv.create_oval(ev.x - 5, ev.y - 5, ev.x + 5, ev.y + 5, outline=HONEY, width=3)
            if len(pts) == 2:
                on_done(pts)
                win.after(500, win.destroy)
        cv.bind("<Button-1>", click)
        win.after(200, win.lift)

    def calib_empty(self):
        if not self.cfg["bag"]["p1"]:
            messagebox.showinfo(APP_TITLE, "Do step 1 first.")
            return

        def done(img, backend):
            self.status("Ready")
            if img is None:
                messagebox.showerror(APP_TITLE, f"Capture failed: {backend.last_error}")
                return
            BagMeter(self.cfg["bag"]).calibrate_empty(img)
            self.save_now()
            self._update_calib_info()
            self.log("“Empty bag” reference saved.")
        self._delayed_grab(done)

    def calib_test(self):
        def done(img, backend):
            self.status("Ready")
            pct = BagMeter(self.cfg["bag"]).percent(img)
            msg = "Calibration incomplete or capture failed." if pct is None else f"Bag read: {pct} %"
            self.log(msg)
            if pct is not None:
                self.set_bag(pct)
            messagebox.showinfo(APP_TITLE, msg)
        self._delayed_grab(done)

    # ---------------- page Réglages ----------------
    def _settings_general(self, page):
        boot = Card(page, "Start with the computer", "Opens Natrux when you log in to your computer.")
        boot.pack(fill="x", padx=12, pady=6)
        on, macro = autostart.state()
        self._boot = {"on": on, "macro": macro}
        self.switch(boot.body, self._boot, "on", "Open Natrux at startup", command=self._boot_changed
                    ).pack(anchor="w", pady=4)
        self.switch(boot.body, self._boot, "macro", "Also open the game and start the macro",
                    command=self._boot_changed).pack(anchor="w", pady=4)
        self.boot_info = label(boot.body, "", 11, justify="left")
        self.boot_info.pack(anchor="w")
        self._boot_text()

        auto = Card(page, "Automation", "What Natrux does on its own.")
        auto.pack(fill="x", padx=12, pady=6)
        for key, text in [
            ("auto_rejoin", "Rejoin the private server when Roblox disconnects, kicks you (AFK) or crashes"),
            ("hotkeys_focus_only", "Start / pause / stop keys (F1, F2, F3) only when the Natrux window is focused"),
            ("update_check", "Look for Natrux updates on GitHub (when it opens, then every 5 min)"),
        ]:
            self.switch(auto.body, self.cfg, key, text).pack(anchor="w", pady=4)
        r = ctk.CTkFrame(auto.body, fg_color="transparent")
        r.pack(fill="x", pady=(6, 0))
        box = ctk.CTkFrame(r, fg_color="transparent")
        box.pack(side="left")
        label(box, "Reconnect every (hours)", 13, TEXT, True).pack(anchor="w")
        label(box, "Like Natro: leaves and rejoins your private server on a schedule (0 = never).", 11).pack(anchor="w")
        self.cfg.setdefault("reconnect_every_h", 0)
        self.stepper(r, self.cfg, "reconnect_every_h", 0, 24).pack(side="right")

        game = Card(page, "Timing", "Waits around resets, converting and starting.")
        game.pack(fill="x", padx=12, pady=6)
        rows = [
            ("Respawn delay", "seconds to wait after a reset", "respawn_delay", 2, 30, 0.5, float),
            ("Max convert time", "seconds (Natro: 300)", "convert_max_s", 10, 900, 5, int),
            ("Wait after converting", "seconds", "convert_extra_s", 0, 60, 1, int),
            ("Start delay", "seconds to switch to Roblox", "start_delay_s", 0, 30, 1, int),
        ]
        game.body.grid_columnconfigure(0, weight=1)
        for r, (title, sub, key, lo, hi, step, cast) in enumerate(rows):
            t = ctk.CTkFrame(game.body, fg_color="transparent")
            t.grid(row=r, column=0, sticky="w", pady=5)
            label(t, title, 13, TEXT, True).pack(anchor="w")
            label(t, sub, 11).pack(anchor="w")
            self.stepper(game.body, self.cfg, key, lo, hi, step, cast).grid(row=r, column=1, sticky="e")

        io = Card(page, "Backup", (
            "Save all your macro settings to a file (backup, or to share your setup), or load them back. "
            "Your Discord webhook and private server link are only included if you say so."))
        io.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(io.body, fg_color="transparent")
        row.pack(fill="x")
        small_button(row, "Export settings…", self.export_settings, primary=True, width=150).pack(side="left")
        small_button(row, "Import settings…", self.import_settings, width=150).pack(side="left", padx=8)

    def _boot_changed(self):
        try:
            autostart.apply(self._boot["on"], self._boot["macro"])
        except OSError as exc:
            messagebox.showerror(APP_TITLE, f"Couldn't change the startup setting: {exc}")
        self._boot_text()

    def _boot_text(self):
        on, macro = self._boot["on"], self._boot["macro"]
        self.boot_info.configure(text=(
            "Turn on the first option too." if macro and not on else
            "Natrux waits for the internet, opens the game, then starts. Stop cancels." if on and macro else
            "Natrux only opens: you start the macro yourself." if on else "Off."))

    def _boot_start(self):
        """Ouvert avec l'ordinateur + « start the macro » : on attend internet, puis on démarre."""
        self._boot_wait = True
        self.log("Opened with the computer: the macro starts in a few seconds (Stop to cancel).")

        def go():
            if self._boot_wait:                  # sinon : annulé avec Stop
                self._boot_wait = False
                self.start(wait_for_game=self.cfg.get("autolaunch", "Background") == "Off")

        def worker():
            time.sleep(10)
            t0 = time.time()
            while self._boot_wait and not internet_ok() and time.time() - t0 < 15 * 60:
                time.sleep(5)
            self.q.put(("call", go))
        threading.Thread(target=worker, daemon=True).start()

    def _settings_look(self, page):
        look = Card(page, "Theme", "How Natrux looks. Natrux restarts to apply it.")
        look.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(look.body, fg_color="transparent")
        row.pack(fill="x")
        for name in THEME_NAMES:
            t = THEMES[name]
            chosen = self.cfg.get("theme", "Ultra modern") == name
            tile = ctk.CTkFrame(row, fg_color=t["BG"], corner_radius=16, border_width=3,
                                border_color=HONEY if chosen else BORDER)
            tile.pack(side="left", padx=(0, 12))
            inner = ctk.CTkFrame(tile, fg_color=t["CARD"], corner_radius=12, border_width=1,
                                 border_color=t["BORDER"])
            inner.pack(fill="x", padx=14, pady=(14, 8))
            ctk.CTkLabel(inner, text=name, font=font(14, True), text_color=t["TEXT"]).pack(padx=16, pady=(10, 2))
            dots = ctk.CTkFrame(inner, fg_color="transparent")
            dots.pack(padx=16, pady=(0, 10))
            for c in (t["START"], t["SEL"], t["HONEY"], t["CARD_2"]):
                ctk.CTkLabel(dots, text="", width=18, height=18, corner_radius=9, fg_color=c).pack(side="left", padx=2)
            # le bouton reste à l'intérieur du cadre (bordure de 3 px, coins arrondis)
            ctk.CTkButton(tile, text="In use" if chosen else "Use this theme", width=140, height=30,
                          corner_radius=15, font=font(12, True), state="disabled" if chosen else "normal",
                          fg_color=t["SEL"], hover_color=t["SEL_HOVER"], text_color=t["ON_SEL"],
                          text_color_disabled=t["ON_SEL"],
                          command=lambda n=name: self.set_theme(n)).pack(fill="x", padx=14, pady=(0, 14))

        pics = Card(page, "Game images (optional)", (
            "Put your own Bee Swarm pictures in these folders, named after what they show "
            "(e.g. “Sunflower.png”, “Wealth Clock.png”, “King Beetle.png”, “Polar Bear.png”). Natrux "
            "shows them instead of its drawn icons."))
        pics.pack(fill="x", padx=12, pady=6)
        prow = ctk.CTkFrame(pics.body, fg_color="transparent")
        prow.pack(fill="x")
        fields_dir = os.path.join(os.path.dirname(GAME_DIR), "fields")
        small_button(prow, "Open fields folder", lambda: self.open_folder(fields_dir), width=150
                     ).pack(side="left", padx=(0, 8))
        small_button(prow, "Open items folder", lambda: self.open_folder(GAME_DIR), width=150
                     ).pack(side="left", padx=(0, 8))
        label(prow, "Restart Natrux after adding pictures.", 11).pack(side="left", padx=8)


    def _settings_discord(self, page):
        disc = Card(page, "Discord", "Messages in a Discord channel of yours, through a webhook.")
        disc.pack(fill="x", padx=12, pady=6)
        label(disc.body, "Webhook (optional)", 13, TEXT, True).pack(anchor="w")
        label(disc.body, "Status messages: start, each cycle, stop", 11).pack(anchor="w")
        entry = ctk.CTkEntry(disc.body, height=34, corner_radius=R_CTRL, fg_color=CARD_2,
                             border_color=BORDER, text_color=TEXT,
                             placeholder_text="https://discord.com/api/webhooks/…")
        if self.cfg["webhook_url"]:
            entry.insert(0, self.cfg["webhook_url"])

        def wh(_=None):
            self.cfg["webhook_url"] = entry.get().strip()
            self.schedule_save()
        entry.bind("<KeyRelease>", wh)
        entry.bind("<FocusOut>", wh)
        entry.pack(fill="x", pady=(6, 0))
        label(disc.body, "Your Discord user ID (to be pinged)", 13, TEXT, True).pack(anchor="w", pady=(12, 0))
        label(disc.body, "Pings you on an unplanned reset, a disconnect or an AFK kick. Discord → "
              "Settings → Advanced → Developer Mode, then right-click your name → Copy User ID.",
              11, wraplength=640, justify="left").pack(anchor="w")
        uid = ctk.CTkEntry(disc.body, height=34, corner_radius=R_CTRL, fg_color=CARD_2,
                           border_color=BORDER, text_color=TEXT, placeholder_text="123456789012345678")
        if self.cfg.get("discord_user_id"):
            uid.insert(0, self.cfg["discord_user_id"])

        def set_uid(_=None):
            self.cfg["discord_user_id"] = uid.get().strip()
            self.schedule_save()
        uid.bind("<KeyRelease>", set_uid)
        uid.bind("<FocusOut>", set_uid)
        uid.pack(fill="x", pady=(6, 0))

        msgs = Card(page, "Messages", "What Natrux posts in your channel, like Natro Macro.")
        msgs.pack(fill="x", padx=12, pady=6)
        for key, text in [
            ("webhook_events", "Status: gathering started / ended, traveling, converting, current honey"),
            ("webhook_screens", "Add a screenshot of the game when converting"),
            ("webhook_hourly", "Hourly report (an image with honey/sec, backpack, buffs, last hour, "
                               "session), every hour on the hour"),
        ]:
            self.switch(msgs.body, self.cfg, key, text).pack(anchor="w", pady=4)
        small_button(msgs.body, "Send a report now", self.send_report_now, primary=True,
                     width=170).pack(anchor="w", pady=(10, 0))

    def send_report_now(self):
        e = self.engine
        stats = getattr(self, "_session_stats", None)
        if not self.cfg.get("webhook_url"):
            messagebox.showinfo(APP_TITLE, "Paste your Discord webhook first.")
            return
        if stats is None or not (e and e.is_alive()):
            messagebox.showinfo(APP_TITLE, "Start the macro first: the report shows what happened "
                                "during this session.")
            return
        if time.time() - getattr(self, "_last_report", 0) < 20:
            self.log("A report was just sent: wait a few seconds before sending another one.")
            return
        self._last_report = time.time()
        self.log("Sending a report to Discord.")
        threading.Thread(target=e.send_hourly_report, kwargs={"manual": True}, daemon=True).start()


    def _settings_keys(self, page):
        keys = Card(page, "Game keys", (
            "If your character goes the wrong way, click “Detect”, then press the "
            "key you actually use in Roblox."))
        keys.pack(fill="x", padx=12, pady=6)
        grid = keys.body
        for c in range(4):
            grid.grid_columnconfigure(c, weight=1, uniform="k")
        for i, (action, title) in enumerate(C.KEY_LABELS.items()):
            tile = ctk.CTkFrame(grid, fg_color=CARD_2, corner_radius=16, border_width=1, border_color=BORDER)
            tile.grid(row=i // 4, column=i % 4, padx=4, pady=4, sticky="nsew")
            label(tile, title, 12).pack(anchor="w", padx=12, pady=(8, 0))
            row = ctk.CTkFrame(tile, fg_color="transparent")
            row.pack(fill="x", padx=12, pady=(2, 10))
            k = ctk.CTkLabel(row, text=pretty(self.cfg["keys"][action]), height=26, corner_radius=6,
                             fg_color=BG, text_color=HONEY, font=font(13, True), width=60)
            k.pack(side="left")
            self.key_labels[action] = k
            ctk.CTkButton(row, text="Detect", width=74, height=26, corner_radius=6, font=font(11, True),
                          fg_color="transparent", hover_color=BORDER, text_color=MUTED, border_width=1,
                          border_color=BORDER, command=lambda a=action: self.detect_key(a)).pack(side="right")
        small_button(keys.body, "Test movement (F8)", self.arm_move_test, primary=True,
                     width=230).grid(row=99, column=0, columnspan=2, sticky="w", padx=4, pady=(12, 0))
        # chiffres tapés dans le jeu (quantité à donner aux abeilles) : Maj sur un clavier AZERTY
        row = ctk.CTkFrame(keys.body, fg_color="transparent")
        row.grid(row=100, column=0, columnspan=4, sticky="w", padx=4, pady=(12, 0))
        self.cfg.setdefault("digits_shift_v2", "auto")
        label(row, "Typing numbers", 12).pack(side="left", padx=(0, 8))
        self.segmented(row, self.cfg, "digits_shift_v2", ["auto", "yes", "no"],
                       labels={"auto": "Auto", "yes": "With Shift (AZERTY)", "no": "Without Shift"}
                       ).pack(side="left")

    def reshare_screen(self):
        """Redemande le partage d'écran PipeWire (pour choisir un autre écran)."""
        if Screen(self.cfg["capture_backend"]).backend != pwcapture.LABEL:
            messagebox.showinfo(APP_TITLE, "Screen sharing is only used with the "
                                f"“{pwcapture.LABEL}” capture tool (or “auto” on Wayland).")
            return
        self.log("Asking for screen sharing: pick your screen in the window that opens, then click Share.")
        self.status("Waiting for screen sharing…")

        def worker():
            try:
                pwcapture.capture().ensure_started(forget_token=True)
                self.log("Screen sharing connected.")
            except Exception as exc:  # noqa: BLE001
                self.log(f"[!] Screen sharing failed: {exc}")
            self.status("Ready")
        threading.Thread(target=worker, daemon=True).start()

    def export_settings(self):
        personal = self.cfg.get("webhook_url") or self.cfg.get("private_server")
        include = bool(personal) and messagebox.askyesno(
            APP_TITLE, "Also export your Discord webhook and private server link?\n\n"
                       "Say No if you want to share this file with someone.")
        path = filedialog.asksaveasfilename(parent=self.root, title="Export Natrux settings",
                                            defaultextension=".json", initialfile="natrux-settings.json",
                                            filetypes=[("Natrux settings", "*.json")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(C.export_data(self.cfg, include), f, indent=2, ensure_ascii=False)
        except OSError as exc:
            messagebox.showerror(APP_TITLE, f"Couldn't save the file:\n{exc}")
            return
        self.log(f"Settings exported to {path}" + (" (with personal data)." if include else "."))

    def import_settings(self):
        if self.engine and self.engine.is_alive():
            messagebox.showinfo(APP_TITLE, "Stop the macro first (F3).")
            return
        path = filedialog.askopenfilename(parent=self.root, title="Import Natrux settings",
                                          filetypes=[("Natrux settings", "*.json"), ("All files", "*")])
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as f:
                payload = json.load(f)
            s = payload.get("settings", {}) if isinstance(payload, dict) else {}
            include = any(s.get(k) for k in C.PERSONAL_KEYS) and messagebox.askyesno(
                APP_TITLE, "This file contains a Discord webhook and/or a private server link.\n"
                           "Import them too? (only if the file is yours)")
            new = C.import_data(self.cfg, payload, include)
        except (OSError, ValueError) as exc:
            messagebox.showerror(APP_TITLE, f"Couldn't import these settings:\n{exc}")
            return
        self.cfg.clear()
        self.cfg.update(new)
        self.save_now()
        self.log(f"Settings imported from {path}.")
        if messagebox.askyesno(APP_TITLE, "Settings imported. Restart Natrux now to apply them everywhere?"):
            self.restart()

    def open_folder(self, path):
        os.makedirs(path, exist_ok=True)
        try:
            subprocess.Popen(["xdg-open", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as exc:
            self.log(f"Could not open {path}: {exc}")

    def set_theme(self, name):
        if self.engine and self.engine.is_alive():
            messagebox.showinfo(APP_TITLE, "Stop the macro first (F3), then change the theme.")
            return
        self.cfg["theme"] = name
        self.save_now()
        if messagebox.askyesno(APP_TITLE, f"Theme “{name}” saved. Restart Natrux now to apply it?"):
            self.restart()

    def restart(self):
        self.on_close(destroy=False)
        os.execv(sys.executable, [sys.executable] + sys.argv)

    def _settings_detection(self, page):
        cap = Card(page, "Screen capture")
        cap.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(cap.body, fg_color="transparent")
        row.pack(fill="x")
        cell = ctk.CTkFrame(row, fg_color="transparent")
        cell.pack(side="left", padx=(0, 26))
        label(cell, "Screenshot tool", 12).pack(anchor="w", pady=(0, 4))
        self.option(cell, self.cfg, "capture_backend", BACKENDS, 220,
                    command=self._update_calib_info).pack(anchor="w")
        cell = ctk.CTkFrame(row, fg_color="transparent")
        cell.pack(side="left", padx=(0, 26))
        label(cell, "Check the bag every (s)", 12).pack(anchor="w", pady=(0, 4))
        self.stepper(cell, self.cfg, "bag_check_interval_s", 0.5, 30, 0.5, float).pack(anchor="w")
        small_button(row, "Share screen again", self.reshare_screen, width=170).pack(side="left", pady=(18, 0))
        label(cap.body, "“auto” uses PipeWire screen sharing on Wayland (like OBS), or the game screen in "
                        "background mode.", 11).pack(anchor="w", pady=(10, 0))
        self._page_calib(page)

    def _settings_background(self, page):
        bg = Card(page, "Background mode (gamescope)", (
            "Plays Roblox in its own virtual screen: the macro sends keys and clicks there, not to your "
            "desktop, so you can keep using your PC. Close your normal Roblox first. F1 / F2 / F3 work "
            "from anywhere."))
        bg.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(bg.body, fg_color="transparent")
        row.pack(fill="x")
        for title, make in [
            ("Game resolution", lambda m: self.option(m, self.cfg, "bg_resolution", BG_RESOLUTIONS, 130)),
        ]:
            cell = ctk.CTkFrame(row, fg_color="transparent")
            cell.pack(side="left", padx=(0, 26))
            label(cell, title, 12).pack(anchor="w", pady=(0, 4))
            make(cell).pack(anchor="w")
        sws = ctk.CTkFrame(row, fg_color="transparent")
        sws.pack(side="left", pady=(18, 0))
        self.switch(sws, self.cfg, "bg_visible", "Show the game window").pack(side="left", padx=(0, 20))
        self.switch(sws, self.cfg, "bg_join", "Join Bee Swarm automatically").pack(side="left", padx=(0, 20))
        self.switch(sws, self.cfg, "bg_viewer", "Open the live view in its own window").pack(side="left")
        lv = ctk.CTkFrame(bg.body, fg_color="transparent")
        lv.pack(fill="x", pady=(12, 0))
        label(lv, "Live view speed (images per second)", 12).pack(side="left", padx=(0, 10))
        self.segmented(lv, self.cfg, "viewer_fps", list(self.VIEWER_FPS), cast=int).pack(side="left")
        label(bg.body, "For the Gather live tile and the pop-out window. Lower it if the macro feels slow.",
              11).pack(anchor="w", pady=(2, 0))
        al = ctk.CTkFrame(bg.body, fg_color="transparent")
        al.pack(fill="x", pady=(12, 0))
        label(al, "F1 when Roblox isn't open: start it", 12).pack(side="left", padx=(0, 10))
        self.segmented(al, self.cfg, "autolaunch", ["Background", "Window", "Off"]).pack(side="left")
        label(bg.body, "Private server link (optional)", 12).pack(anchor="w", pady=(12, 4))
        ps = ctk.CTkEntry(bg.body, height=34, corner_radius=R_CTRL, fg_color=CARD_2, border_color=BORDER,
                          text_color=TEXT, placeholder_text="https://www.roblox.com/share?code=…&type=Server")
        if self.cfg.get("private_server"):
            ps.insert(0, self.cfg["private_server"])

        def ps_changed(_=None):
            self.cfg["private_server"] = ps.get().strip()
            self.schedule_save()
        ps.bind("<KeyRelease>", ps_changed)
        ps.bind("<FocusOut>", ps_changed)
        ps.pack(fill="x")
        label(bg.body, "Empty = a public Bee Swarm server. Used when “Join Bee Swarm automatically” is on.",
              11).pack(anchor="w", pady=(2, 0))
        btns = ctk.CTkFrame(bg.body, fg_color="transparent")
        btns.pack(fill="x", pady=(12, 0))
        small_button(btns, "Start game in background", self.bg_start, primary=True, width=200).pack(side="left")
        small_button(btns, "Open live view", self.open_viewer, width=130).pack(side="left", padx=(8, 0))
        small_button(btns, "Stop", self.bg_stop, danger=True, width=80).pack(side="left", padx=8)
        self.bg_info = label(btns, "Off", 12)
        self.bg_info.pack(side="left", padx=12)


    SETTINGS_SECTIONS = [
        ("General", "Startup, automation, timing"),
        ("Keys", "Game keys and test"),
        ("Discord", "Webhook and pings"),
        ("Appearance", "Theme and pictures"),
        ("Detection", "Screen capture"),
        ("Background", "Game screen, auto-start"),
        ("Paths", "Community patterns, field paths"),
        ("Log", "What the macro did"),
        ("About", "Updates, credits"),
    ]

    SETTINGS_PICS = {"Detection": "Focus", "About": "app", "Discord": "Discord"}

    def _page_settings(self, page):
        """Réglages : un menu à gauche (une ligne par rubrique) et la rubrique à droite. Chaque
        rubrique est courte, pour ne plus rien cacher tout en bas d'une longue page."""
        builders = {"General": self._settings_general, "Keys": self._settings_keys,
                    "Discord": self._settings_discord, "Appearance": self._settings_look,
                    "Detection": self._settings_detection, "Background": self._settings_background,
                    "Paths": self._page_paths, "Log": self._page_log, "About": self._page_about}
        wrap = ctk.CTkFrame(page, fg_color="transparent")
        wrap.pack(fill="both", expand=True)
        side = ctk.CTkFrame(wrap, fg_color=CARD, corner_radius=R_TILE, border_width=1, border_color=BORDER,
                            width=210)
        side.pack(side="left", fill="y", padx=(12, 6), pady=6)
        side.pack_propagate(False)
        body = ctk.CTkFrame(wrap, fg_color="transparent")
        body.pack(side="left", fill="both", expand=True)
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1)
        self._settings_frames, self._settings_btns = {}, {}
        for name, sub in self.SETTINGS_SECTIONS:
            b = ctk.CTkButton(side, text=name, anchor="w", height=40, corner_radius=12,
                              image=card_pic(self.SETTINGS_PICS.get(name, name), 22), compound="left",
                              font=font(14, True), fg_color="transparent", hover_color=CARD_2,
                              text_color=TEXT, command=lambda n=name: self.settings_tabs.set(n))
            b.pack(fill="x", padx=8, pady=(10 if name == "General" else 2, 0))
            self._settings_btns[name] = b
            frame = (ctk.CTkFrame(body, fg_color="transparent") if name == "Log"
                     else self.scroll_frame(body))
            builders[name](frame)
            frame.grid(row=0, column=0, sticky="nsew")
            self._settings_frames[name] = frame
        app = self

        class Nav:                               # garde l'ancienne interface (get / set)
            current = None

            def get(self):
                return self.current

            def set(self, name):
                if name not in app._settings_frames:
                    return
                for n in app._settings_frames:
                    app._settings_btns[n].configure(hover_color=SEL_HOVER if n == name else CARD_2,
                                                    fg_color=SEL if n == name else "transparent",
                                                    text_color=ON_SEL if n == name else TEXT)
                app._raise(app._settings_frames[name])
                self.current = name
        self.settings_tabs = Nav()
        self._tabs_restyle = lambda: None
        self.settings_tabs.set("General")

    def open_settings(self, tab):
        self.show_page("settings")
        self.settings_tabs.set(tab)

    def detect_key(self, action):
        self.log(f"Press the key you use in the game for “{C.KEY_LABELS[action]}”…")
        self.status("Waiting for a key…")
        self.key_labels[action].configure(text="…")
        self.listener.capture_next = lambda name: self.q.put(("detected", action, name))

    # ---------------- page Journal ----------------
    def _page_log(self, page):
        card = ctk.CTkFrame(page, fg_color=CARD, corner_radius=R_TILE, border_width=1, border_color=BORDER)
        card.pack(fill="x", padx=12, pady=6)
        self.preview = ctk.CTkLabel(card, text="The live game view appears here in background mode "
                                               "(Settings → Background).",
                                    text_color=MUTED, font=font(12), height=48)
        self.preview.pack(padx=12, pady=8)
        self.preview_img = tk.Label(card, bg=CARD, bd=0, highlightthickness=0)   # image du jeu
        self._preview_photo = None
        self._preview_busy = False
        self._preview_on = False
        self._preview_errors = set()
        opts = ctk.CTkFrame(page, fg_color="transparent")
        opts.pack(fill="x", padx=14, pady=(2, 0))
        self.switch(opts, self.cfg, "detailed_log", "Detailed log (every step: paths, camera, drift, "
                    "bag, speed)").pack(side="left")
        box = ctk.CTkTextbox(page, fg_color=CARD, corner_radius=R_TILE, border_width=1, border_color=BORDER,
                             text_color=TEXT, font=font(12, mono=True),
                             wrap="word")
        box.pack(fill="both", expand=True, padx=12, pady=6)
        box.tag_config("time", foreground=MUTED)
        box.tag_config("warn", foreground=HONEY)
        box.configure(state="disabled")
        self.log_box = box

    # ---------------- page À propos ----------------
    def _page_about(self, page):
        head = ctk.CTkFrame(page, fg_color=CARD, corner_radius=R_TILE, border_width=1, border_color=BORDER)
        head.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(head, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=22)
        ctk.CTkLabel(row, image=ctk.CTkImage(app_icon(), size=(88, 88)), text="").pack(side="left")
        names = ctk.CTkFrame(row, fg_color="transparent")
        names.pack(side="left", padx=20)
        label(names, APP_TITLE, 26, TEXT, True).pack(anchor="w")
        label(names, f"Version {APP_VERSION} · Bee Swarm Simulator macro for Linux", 13).pack(anchor="w")
        label(names, f"Made by {APP_AUTHOR}, with Claude (Anthropic)", 15, HONEY, True).pack(anchor="w", pady=(10, 0))

        upd = Card(page, "Updates", "Natrux is updated from GitHub (github.com/Nezz28/Natrux). "
                   "Your settings, paths and logs are never touched.")
        upd.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(upd.body, fg_color="transparent")
        row.pack(fill="x")
        small_button(row, "Check now", lambda: self.check_updates(quiet=False), width=120).pack(side="left")
        # « Update now » n'apparaît que lorsqu'une mise à jour a été trouvée
        self.about_update_btn = small_button(row, "Update now", self.update_now, primary=True, width=120)
        self.about_update_info = label(row, "", 12, justify="left", wraplength=560)
        self.about_update_info.pack(side="left", padx=12, fill="x", expand=True)

        credits = Card(page, "Credits")
        credits.pack(fill="x", padx=12, pady=6)
        for title, text in [
            ("Natro Macro — NatroTeam",
             "Paths, gather patterns, field settings, quest data and screen images come from Natro Macro "
             "(github.com/NatroTeam/NatroMacro), GNU GPL v3."),
            ("Sober — VinegarHQ", "Runs Roblox on Linux."),
            ("gamescope — Valve", "The virtual game screen used by the background mode."),
        ]:
            label(credits.body, title, 13, TEXT, True).pack(anchor="w")
            label(credits.body, text, 12, justify="left", wraplength=620).pack(anchor="w", pady=(0, 10))

        lic = Card(page, "License", (
            "Natrux is free software under the GNU GPL v3 (LICENSE file): you can use, share and "
            "modify it, as long as you keep it under the same license and keep the credits. "
            "Unofficial project: not made or supported by the NatroTeam. "
            "Not affiliated with Roblox or Onett."))
        lic.pack(fill="x", padx=12, pady=6)

    # ---------------- mises à jour (GitHub) ----------------
    def _git(self, *args, timeout=60):
        """git sans jamais rester bloqué : pas de demande de mot de passe, messages en anglais, et
        accepte le dossier même s'il appartient à un autre utilisateur (installé avec sudo)."""
        env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="", SSH_ASKPASS="", LC_ALL="C")
        return subprocess.run(["git", "-c", f"safe.directory={C.BASE_DIR}", "-C", C.BASE_DIR, *args],
                              capture_output=True, text=True, timeout=timeout, env=env,
                              stdin=subprocess.DEVNULL)

    def _upstream(self):
        """La branche GitHub à suivre : @{u}, sinon origin/<branche par défaut>, sinon origin/main."""
        for ref in ("@{u}", "origin/HEAD", "origin/main", "origin/master"):
            r = self._git("rev-parse", "--verify", "--quiet", ref)
            if r.returncode == 0 and r.stdout.strip():
                return ref
        return None

    @staticmethod
    def _git_problem(exc_or_text):
        """Explication lisible d'un échec de git (pour la page About et le Log)."""
        if isinstance(exc_or_text, FileNotFoundError):
            return "git isn't installed. Install it (sudo dnf install git), then try again."
        if isinstance(exc_or_text, subprocess.TimeoutExpired):
            return "GitHub didn't answer in time. Check your internet and try again."
        text = str(exc_or_text).strip()
        low = text.lower()
        if any(k in low for k in ("could not resolve host", "unable to access", "network is unreachable",
                                  "connection timed out", "failed to connect", "connection refused")):
            return "Couldn't reach GitHub. Check your internet and try again."
        if "dubious ownership" in low:
            return "git refuses this folder (owned by another user). Run: sudo chown -R $USER " + C.BASE_DIR
        if "authentication" in low or "could not read username" in low or "terminal prompts disabled" in low:
            return "GitHub asked for a login: the address of the repository is wrong. Reinstall with git clone."
        if "would be overwritten" in low or "local changes" in low:
            return ("Some Natrux files were changed on this PC. To take GitHub's version: "
                    "git checkout -- . then Update again (your settings are not touched).")
        if "not possible to fast-forward" in low or "diverg" in low:
            return ("This copy has its own commits. To take GitHub's version: "
                    "git reset --hard origin/main (your settings are not touched).")
        last = text.splitlines()[-1] if text else "git failed"
        return last[:200]

    def _about_update_text(self, text):
        if getattr(self, "about_update_info", None) is not None:
            try:
                self.about_update_info.configure(text=text)
            except tk.TclError:
                pass

    def check_updates(self, quiet=False):
        """Regarde sur GitHub s'il y a une nouvelle version (git fetch), sans rien changer.
        Bouton « Check now » : le résultat (ou la raison de l'échec) s'affiche à côté du bouton."""
        if getattr(self, "_checking", False):
            return
        if not os.path.isdir(os.path.join(C.BASE_DIR, ".git")):
            if not quiet:
                msg = ("This copy wasn't installed with git clone (ZIP download?), so it can't update "
                       "itself. Reinstall it with the command in the README; copy your settings/ folder over.")
                self._about_update_text("Can't update this copy: see the Log.")
                self.log("[!] Updates: " + msg)
                messagebox.showwarning(f"{APP_TITLE} — Updates", msg)
            return
        self._checking = True
        if not quiet:
            self._about_update_text("Checking GitHub…")

        def fail(why):
            self.log(f"[!] Couldn't check for updates: {why}")
            self.q.put(("call", lambda: self._about_update_text("Check failed: " + why)))

        def worker():
            try:
                r = self._git("fetch", "--quiet", "origin")
                if r.returncode != 0:
                    if not quiet:
                        fail(self._git_problem(r.stderr or r.stdout))
                    return
                up = self._upstream()
                if not up:
                    if not quiet:
                        fail("no GitHub branch found for this copy. Reinstall with git clone.")
                    return
                cnt = self._git("rev-list", "--count", f"HEAD..{up}")
                if cnt.returncode != 0:
                    if not quiet:
                        fail(self._git_problem(cnt.stderr or cnt.stdout))
                    return
                n = int(cnt.stdout.strip() or 0)
                log = self._git("log", "--format=• %s", "-n", "8", f"HEAD..{up}").stdout.strip()
                head = self._git("rev-parse", up).stdout.strip()
            except Exception as exc:  # noqa: BLE001
                if not quiet:
                    fail(self._git_problem(exc))
                return
            finally:
                self._checking = False
            if n:
                self.q.put(("call", lambda: self._offer_update(n, log, head, quiet)))
            else:
                self.q.put(("call", self._no_update))
                if not quiet:
                    self.log("Natrux is up to date.")
        threading.Thread(target=worker, daemon=True).start()

    def _update_watch(self):
        """Natrux ouvert : on revérifie GitHub toutes les 5 minutes, pour proposer la mise à jour
        dès qu'une nouvelle version est poussée (si l'option est activée)."""
        if self.cfg.get("update_check", True):
            self.check_updates(quiet=True)
        self.root.after(5 * 60 * 1000, self._update_watch)

    def _no_update(self):
        for w in (getattr(self, "about_update_btn", None),):
            if w is not None:
                w.pack_forget()
        if getattr(self, "about_update_info", None) is not None:
            self.about_update_info.configure(text="Natrux is up to date.")

    def _offer_update(self, n, changes, head="", quiet=False):
        # pas de bouton en haut : la mise à jour se fait dans Settings → About (ou la fenêtre ci-dessous)
        if getattr(self, "about_update_btn", None) is not None:
            if not self.about_update_btn.winfo_ismapped():
                self.about_update_btn.pack(side="left", padx=8, before=self.about_update_info)
            self.about_update_info.configure(text=f"{n} new change{'s' if n > 1 else ''} on GitHub.")
        if quiet and head and head == getattr(self, "_offered_head", None):
            return                               # déjà proposée : pas de fenêtre à chaque vérification
        self._offered_head = head
        self.log(f"Update available on GitHub: {n} new change{'s' if n > 1 else ''}.")
        if self.engine and self.engine.is_alive():
            self.log("Update it from Settings → About once the macro is stopped.")
            return
        if messagebox.askyesno("Update available", f"A new version of Natrux is on GitHub "
                               f"({n} change{'s' if n > 1 else ''}):\n\n{changes}\n\n"
                               "Natrux restarts afterwards. Your settings are kept.",
                               yes="Update now", no="Later"):
            self.update_now()

    def update_now(self):
        if self.engine and self.engine.is_alive():
            self.log("Stop the macro first (F3).")
            self._about_update_text("Stop the macro first (F3), then click Update now.")
            return
        self.log("Updating Natrux from GitHub…")
        self._about_update_text("Updating…")

        def worker():
            try:
                up = self._upstream()
                r = (self._git("merge", "--ff-only", up, timeout=180) if up and up != "@{u}"
                     else self._git("pull", "--ff-only", timeout=180))
            except Exception as exc:  # noqa: BLE001
                why = self._git_problem(exc)
                self.log("[!] Update failed: " + why)
                self.q.put(("call", lambda: self._about_update_text("Update failed: see the Log.")))
                return
            if r.returncode != 0:
                why = self._git_problem(r.stderr or r.stdout)
                self.log("[!] Update failed: " + why)
                self.q.put(("call", lambda: self._about_update_text("Update failed: see the Log.")))
                return
            self.log("Updated. Restarting Natrux…")
            self.q.put(("call", self._restart))
        threading.Thread(target=worker, daemon=True).start()

    def _restart(self):
        try:
            self.save_now()
            background.session().stop()
        except Exception:  # noqa: BLE001
            pass
        os.execv(sys.executable, [sys.executable] + sys.argv)

    # ---------------- aperçu du jeu (mode arrière-plan) ----------------
    def _preview_tick(self):
        """Quand le jeu n'est plus là : remet les textes d'attente (les images viennent du flux)."""
        if not background.session().ready:
            if self._preview_on:
                self._preview_on = False
                self.preview_img.pack_forget()
                self.preview.pack(padx=12, pady=8)
            if getattr(self, "_live_on", False):
                self._live_on = False
                self.live_img.place_forget()
                self.live_placeholder.place(relx=0.5, rely=0.5, anchor="center")
                for w in self._live_overlays:
                    w.place(**self._overlay_place[w])
        self.root.after(1000, self._preview_tick)

    def _preview_error(self, err):
        if err not in self._preview_errors:          # chaque erreur une seule fois dans le Log
            self._preview_errors.add(err)
            self.log(f"[!] Live game view: {err}")

    def _show_preview(self, img, err=None, target="log"):
        self._preview_busy = False
        if err:
            self._preview_error(err)
            return
        if img is None or not background.session().ready:
            return
        try:
            photo = self._preview_photo
            if photo is None or (photo.width(), photo.height()) != img.size:
                self._preview_photo = ImageTk.PhotoImage(img)
                self.preview_img.configure(image=self._preview_photo)
            else:
                photo.paste(img)                    # mise à jour sur place, sans rien recréer
            if not self._preview_on:
                self.preview.pack_forget()
                self.preview_img.pack(padx=12, pady=8)
                self._preview_on = True
        except Exception as exc:  # noqa: BLE001
            self._preview_error(f"{type(exc).__name__}: {exc}")

    def refresh_paths(self):
        use_custom = self.cfg.get("use_custom_paths", True)
        for key, badges in self.badges.items():
            badges = [b for b in badges if b.winfo_exists()]
            self.badges[key] = badges
            if key[0] == "name":
                for b in badges:
                    b.set(C.has_path(key[1]))
                continue
            name = self.cfg["field_slots"][key[1]]["field"] if key[0] == "slot" else key[1]
            custom = use_custom and C.has_path(name)
            for b in badges:
                b.set_source(custom)

    def _busy(self):
        if self.engine and self.engine.is_alive():
            self.log("An action is already running (F3 to stop it).")
            return True
        if self.listener.recording is not None:
            self.log("Recording in progress: F9 to finish it.")
            return True
        return False

    def input_dev(self):
        """Clavier/souris de la macro : l'écran de gamescope en mode arrière-plan, sinon uinput."""
        s = background.session()
        return s.input if s.ready else self.kb

    def make_screen(self):
        if background.session().ready:
            return Screen(background.LABEL)
        return Screen(self.cfg["capture_backend"])

    # ---------------- mode arrière-plan ----------------
    # ---------------- fenêtre « vue du jeu » (mode arrière-plan sans fenêtre) ----------------
    VIEWER_FPS = (10, 20, 30, 60)

    def open_viewer(self):
        """Fenêtre redimensionnable qui montre le jeu en direct. On ne peut pas cliquer dedans :
        elle ne fige rien et ne capture pas la souris. La cadence se règle en bas (10 à 60 i/s)."""
        v = getattr(self, "viewer", None)
        if v is not None and v.winfo_exists():
            v.deiconify()
            v.lift()
            return
        v = ctk.CTkToplevel(self.root, fg_color=BG)
        v.title(f"{APP_TITLE} — game view")
        v.geometry("960x600")
        v.minsize(320, 220)
        self.viewer = v
        bar = ctk.CTkFrame(v, fg_color=BG)
        bar.pack(side="bottom", fill="x", padx=10, pady=(4, 8))
        label(bar, "Speed: Settings → Background", 12, MUTED).pack(side="left", padx=4)
        self._viewer_rate = ctk.CTkLabel(bar, text="", font=font(12, mono=True), text_color=MUTED)
        self._viewer_rate.pack(side="right", padx=4)
        self._viewer_img = tk.Label(v, bg=BG, bd=0, highlightthickness=0, fg=MUTED,
                                    text="Waiting for the game screen…\n(Settings → Background → Start game in background)",
                                    font=("TkDefaultFont", 11))
        self._viewer_img.pack(fill="both", expand=True)
        self._viewer_photo = None
        self._viewer_frames = []
        v.protocol("WM_DELETE_WINDOW", self._close_viewer)

    def _close_viewer(self):
        v = getattr(self, "viewer", None)
        self.viewer = None
        if v is not None:
            v.destroy()

    # ---------------- flux en direct (tuile Gather + fenêtre) ----------------
    def _start_stream(self):
        """Un fil lit le flux du jeu à la cadence choisie (Settings → Background) et prépare les
        images pour la tuile Gather et la fenêtre « vue du jeu » ; l'interface les affiche dès
        qu'elles arrivent. Rien n'est lu quand aucune des deux n'est visible."""
        self._stream_lock = threading.Lock()
        self._stream_want = {}            # cible -> taille voulue, mis à jour par l'interface
        self._stream_out = {}             # cible -> dernière image prête
        self._stream_err = None
        self._stream_size = None          # vraie taille de l'image du jeu
        self._viewer_frames = []
        self._live_mask = (None, None)

        def worker():
            while True:
                started = time.monotonic()
                with self._stream_lock:
                    want = dict(self._stream_want)
                s = background.session()
                if not want or not s.ready:
                    time.sleep(0.3)
                    continue
                try:
                    frame = s.capture.grab()
                    self._stream_size = frame.size
                    out = {}
                    if "live" in want:
                        out["live"] = self._draw_live_overlay(
                            self._rounded_live(ImageOps.fit(frame, want["live"], Image.BILINEAR)))
                    if "viewer" in want:
                        out["viewer"] = ImageOps.contain(frame, want["viewer"], Image.BILINEAR)
                    if "log" in want:
                        out["log"] = ImageOps.contain(frame, want["log"], Image.BILINEAR)
                    with self._stream_lock:
                        self._stream_out.update(out)
                except Exception as exc:  # noqa: BLE001
                    self._stream_err = f"{type(exc).__name__}: {exc}"
                    time.sleep(0.5)
                fps = self.cfg.get("viewer_fps", 30) or 30
                time.sleep(max(0.0, 1.0 / fps - (time.monotonic() - started)))

        threading.Thread(target=worker, daemon=True).start()
        self._stream_show()

    def _live_res_text(self, size):
        """Étiquette de la vue du jeu. `size` : taille de la dernière image reçue (jeu lancé), sinon
        le réglage. La taille de gamescope est fixée à son lancement : si le réglage a changé
        depuis, on le dit."""
        wanted = self.cfg.get("bg_resolution", "1280x720").replace("x", "×")
        if size is None:
            return f"{wanted} · background"
        actual = f"{size[0]}×{size[1]}"
        return f"{actual} · background" if actual == wanted else f"{actual} · {wanted} after game restart"

    def _update_live_res(self, ready):
        if not ready:
            self._stream_size = None
        txt = self._live_res_text(self._stream_size)
        if txt != self.live_res.cget("text"):
            self.live_res.configure(text=txt)

    def _update_live_speed(self):
        e = self.engine
        txt = getattr(e, "speed_text", "") if (e is not None and e.is_alive()) else ""
        if txt == self._live_speed_text:
            return
        self._live_speed_text = txt
        if txt:
            self.live_speed.configure(text=txt)
            if not self.live_speed.winfo_ismapped():
                self.live_speed.pack(side="left", padx=(6, 0))
        else:
            self.live_speed.pack_forget()

    def _draw_live_overlay(self, img):
        """Étiquettes (LIVE, résolution, vitesse) et barre du bas, dessinées dans l'image du jeu
        (fil du flux). Le calque est gardé tant que rien ne change."""
        spec = self._overlay_spec
        if spec is None:
            return img
        key = (img.size, spec)
        cached_key, layer = self._overlay_cache
        if cached_key != key:
            layer, btns = live_overlay_layer(img.size, *spec)
            self._overlay_cache = (key, layer)
            self._live_btns = btns
        out = img.convert("RGBA")
        out.alpha_composite(layer)
        return out.convert("RGB")

    def _live_hit(self, event):
        if event is None:
            return None
        for name, (x0, y0, x1, y1) in self._live_btns.items():
            if x0 <= event.x <= x1 and y0 <= event.y <= y1:
                return name
        return None

    def _live_motion(self, event):
        hit = self._live_hit(event)
        if hit != self._live_hover:
            self._live_hover = hit
            self.live_img.configure(cursor="hand2" if hit else "")

    def _live_click(self, event):
        hit = self._live_hit(event)
        if hit == "pop":
            self.open_viewer()
        elif hit == "log":
            self.open_settings("Log")

    def _rounded_live(self, img):
        """Coins arrondis de l'image dans la tuile (masque gardé tant que la taille ne change pas)."""
        size, mask = self._live_mask
        if size != img.size:
            mask = Image.new("L", img.size, 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, img.size[0] - 1, img.size[1] - 1],
                                                   radius=R_TILE - 2, fill=255)
            self._live_mask = (img.size, mask)
        out = Image.new("RGB", img.size, BG)
        out.paste(img, (0, 0), mask)
        return out

    def _stream_show(self):
        want = {}
        ready = background.session().ready
        if getattr(self, "current_page", None) == "gather":
            want["live"] = (max(self.live_tile.winfo_width() - 4, 64), max(self.live_tile.winfo_height() - 4, 36))
        elif getattr(self, "current_page", None) == "settings" and self.settings_tabs.get() == "Log":
            want["log"] = (640, 360)
        v = getattr(self, "viewer", None)
        viewer_open = v is not None and v.winfo_exists()
        if viewer_open:
            want["viewer"] = (max(self._viewer_img.winfo_width(), 64), max(self._viewer_img.winfo_height(), 36))
        with self._stream_lock:
            self._stream_want = want
            out, self._stream_out = self._stream_out, {}
        if self._stream_err:
            self._preview_error(self._stream_err)
            self._stream_err = None
        now = time.monotonic()
        if ready and "live" in out:
            img = out["live"]
            photo = self._live_photo
            if photo is None or (photo.width(), photo.height()) != img.size:
                self._live_photo = ImageTk.PhotoImage(img)
                self.live_img.configure(image=self._live_photo)
            else:
                photo.paste(img)
            if not self._live_on:
                self.live_placeholder.place_forget()
                self.live_img.place(relx=0.5, rely=0.5, anchor="center")
                # au-dessus du fond dessiné de la tuile, sous les étiquettes et la barre du bas
                self.live_img.lift()
                for w in self._live_overlays:
                    w.place_forget()
                self._live_on = True
        if ready and "log" in out:
            self._show_preview(out["log"])
        self._update_live_speed()
        self._update_live_res(ready)
        if getattr(self, "live_phase", None) is not None:
            self._overlay_spec = (self.live_phase.cget("text"), self.live_res.cget("text"),
                                  self._live_speed_text or "", self._live_hover)
        if viewer_open and "viewer" in out:
            img = out["viewer"]
            photo = self._viewer_photo
            if photo is None or (photo.width(), photo.height()) != img.size:
                self._viewer_photo = ImageTk.PhotoImage(img)
                self._viewer_img.configure(image=self._viewer_photo, text="")
            else:
                photo.paste(img)
            self._viewer_frames.append(now)
        if viewer_open:
            self._viewer_frames = [t for t in self._viewer_frames if now - t < 1.0]
            self._viewer_rate.configure(text=f"{len(self._viewer_frames)} fps")
        self.root.after(8 if (want and ready) else 250, self._stream_show)

    def bg_start(self, then=None):
        s = background.session()
        if s.running:
            self.log("The game screen is already running.")
            return
        if self.engine and self.engine.is_alive():
            self.log("Stop the macro first (F3).")
            return
        missing = background.check()
        if missing:
            messagebox.showerror(APP_TITLE, "Background mode needs:\n• " + "\n• ".join(missing))
            return
        if self.cfg.get("bg_resolution") not in BG_RESOLUTIONS:
            self.cfg["bg_resolution"] = "1280x720"          # taille retirée (144p, 4K, 8K, 16K)
        w, h = (int(v) for v in self.cfg["bg_resolution"].split("x"))
        try:
            url = background.join_link(self.cfg.get("private_server", ""))
        except ValueError as exc:
            messagebox.showerror(APP_TITLE, f"Private server link: {exc}.\n"
                                 "Copy the link from the game page → Servers → your private server → Copy link.")
            return
        if self.cfg.get("private_server", "").strip() and self.cfg.get("bg_join", True):
            self.log("Joining your private server.")
        self.status("Starting the game screen…")
        self._bg_text("Starting… (Roblox can take a minute)")

        def worker():
            try:
                s.start(w, h, visible=self.cfg.get("bg_visible", True), log=self.log,
                        join_bss=self.cfg.get("bg_join", True), join_url=url)
                self.log("Background mode on: the macro now plays in the game screen. "
                         "Press F1 when Bee Swarm is loaded.")
                self.q.put(("call", lambda: self._bg_text(f"Running · {w}x{h} · F1 to start the macro")))
                if not self.cfg.get("bg_visible", True) and self.cfg.get("bg_viewer", False):
                    self.q.put(("call", self.open_viewer))
                if then:
                    self.q.put(("call", then))
            except Exception as exc:  # noqa: BLE001
                self.log(f"[!] Background mode failed: {exc}")
                self.q.put(("call", lambda: self._bg_text(f"Failed: {exc}")))
            self.status("Ready")
            self.q.put(("call", self._update_calib_info))
        threading.Thread(target=worker, daemon=True).start()

    def bg_stop(self):
        if self.engine and self.engine.is_alive():
            self.stop()
        background.session().stop()
        self.log("Background mode off (game screen closed).")
        self._bg_text("Off")
        self._update_calib_info()

    def _bg_text(self, text):
        if getattr(self, "bg_info", None):
            self.bg_info.configure(text=text)

    def _need_kb(self):
        if not self.input_dev():
            messagebox.showerror(APP_TITLE, f"Virtual keyboard unavailable:\n{self.kb_error}")
            return False
        return True

    def _start_now_if_background(self):
        """Jeu en arrière-plan : il n'a pas le focus, donc pas de F8 à faire dedans. Le test part tout de suite."""
        if not self.pending or (self.engine and self.engine.is_alive()) or not background.session().ready:
            return
        what, fn = self.pending
        self.pending = None
        self.log(f"The game runs in the background: starting the {what} now, no F8 needed.")
        fn()

    def arm_record(self, name):
        if self._busy() or not self._need_kb():
            return
        self.pending = (f"record “{name}”", lambda: self._start_record(name))
        self.log(f"Ready to record “{name}”. Go to Roblox and press "
                 f"{pretty(self.cfg['hotkeys']['action'])}.")
        self.status(f"F8 in Roblox to record “{name}”")

    def _start_record(self, name):
        def after_reset(engine):
            if engine.stopped_by_user:
                self.status("Recording cancelled")
                return
            self.recording_name = name
            self.listener.start_recording()
            self.log(f"● Recording “{name}”… F9 to finish.")
            self.status(f"● Recording “{name}” — F9")
        self.engine = Engine(self.cfg, self.input_dev(), self.make_screen(), self.log, self.status,
                             job=lambda e: e.reset_character(convert=False), on_finish=after_reset)
        self.engine.start()

    def _finish_record(self):
        events = self.listener.stop_recording()
        name, self.recording_name = self.recording_name, None
        if not events:
            self.log("No keys recorded, path not saved.")
        else:
            C.save_path(name, events)
            self.log(f"Path “{name}” saved ({len(events)} events, {events[-1][0]:.1f} s).")
        self.status("Ready")
        self.refresh_paths()

    def arm_test(self, name):
        if self._busy() or not self._need_kb():
            return
        if not C.has_path(name):
            self.log(f"No path for “{name}”.")
            return
        self.pending = (f"test “{name}”", lambda: self._run_job(
            lambda e: (e.reset_character(convert=False), e.play_path(name)), f"Test “{name}”"))
        self.log(f"Go to Roblox and press F8 to test “{name}”.")
        self.status(f"F8 in Roblox to test “{name}”")
        self._start_now_if_background()

    def arm_move_test(self):
        if self._busy() or not self._need_kb():
            return

        def job(e):
            for d in ("forward", "back", "left", "right"):
                e.nm_walk(2, d)
                e.wait(0.3)
        self.pending = ("test movement", lambda: self._run_job(job, "Movement test"))
        self.log("Go to Roblox and press F8: forward, back, left, right.")
        self.status("F8 in Roblox to test movement")
        self._start_now_if_background()

    def arm_field_test(self, field):
        if self._busy() or not self._need_kb():
            return

        def job(e):
            e.reset_character(convert=False)
            e.set_phase(f"Test: going to {field}")
            e.goto_field(field)
            e.log(f"Made it to {field}? Heading back in 3 s.")
            e.wait(3)
            e.set_phase(f"Test: back from {field}")
            e.run_script("wf", natro.path_id(field))
            e.log("Test done: you should be back near your hive (ramp or hive slot).")
        self.pending = (f"test {field}", lambda: self._run_job(job, f"{field} path test"))
        self.log(f"Go to Roblox and press F8 to test the round trip to {field}.")
        self.status(f"F8 in Roblox to test {field}")
        self._start_now_if_background()

    def arm_feed_test(self):
        """Donne 1 Blueberry à une abeille, comme pour une quête (View Hive → Use Item, sinon l'inventaire)."""
        if self._busy() or not self._need_kb():
            return
        from core import feed
        self.pending = ("test feeding", lambda: self._run_job(
            lambda e: feed.feed(e, "Blueberry", 1), "Feeding test"))
        self.log("Stand anywhere in Roblox and press F8: Natrux resets, then gives 1 Blueberry to a bee.")
        self.status("F8 in Roblox to test feeding")
        self._start_now_if_background()

    def arm_reset_test(self):
        if self._busy() or not self._need_kb():
            return
        self.pending = ("test the reset", lambda: self._run_job(
            lambda e: e.reset_character(convert=False), "Reset test"))
        self.log("Go to Roblox and press F8: reset, then camera alignment. "
                 "At the end, the camera should face away from your hive.")
        self.status("F8 in Roblox to test the reset")
        self._start_now_if_background()

    def _run_job(self, job, text):
        self.status(text)
        self.engine = Engine(self.cfg, self.input_dev(), self.make_screen(), self.log, self.status,
                             job=job, on_finish=lambda e: self.status("Ready"))
        self.engine.start()

    def delete_path(self, name):
        if C.has_path(name) and messagebox.askyesno(APP_TITLE, f"Delete the path “{name}”?"):
            C.delete_path(name)
            self.refresh_paths()

    # ---------------- contrôle ----------------
    def game_running(self):
        """Roblox (Sober) est-il ouvert ? (écran de gamescope, ou fenêtre normale)"""
        if background.session().running:
            return True
        try:
            r = subprocess.run(["pgrep", "-f", background.SOBER], capture_output=True, timeout=5)
            return r.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return True                          # dans le doute, on ne relance pas le jeu

    def start(self, wait_for_game=False):
        e = self.engine
        if (not wait_for_game and e is not None and e.is_alive()
                and str(getattr(e, "phase", "")).startswith("Waiting for Roblox")):
            e.skip_wait = True                   # déjà dans le jeu : F1 / Start = on y va
            return
        if self._busy():
            return
        mode = self.cfg.get("autolaunch", "Background")
        if not wait_for_game and mode != "Off" and not self.game_running():
            self.launch_game_then_start(mode)
            return
        if not self._need_kb():
            return
        self.save_now()
        self.pending = None
        self._user_stopped = False
        self.started_at = time.time()
        h = float(self.cfg.get("reconnect_every_h", 0))
        if h > 0 and not getattr(self, "_rejoining", False):
            self._next_reconnect = time.time() + h * 3600
        self.log("Starting the macro.")
        self.engine = Engine(self.cfg, self.input_dev(), self.make_screen(), self.log,
                             self.status, on_finish=self._engine_finished,
                             save_cfg=lambda: self.q.put(("call", self.save_now)),
                             wait_for_game=wait_for_game)
        # après une reconnexion automatique, la session (stats, rapport horaire) continue
        if getattr(self, "_session_stats", None) is not None and getattr(self, "_rejoining", False):
            self.engine.stats = self._session_stats
            self.engine._report_hour = getattr(self, "_session_report_hour", None)
        self._rejoining = False
        self._session_stats = self.engine.stats
        self.engine.start()

    def _reconnect_tick(self):
        """Reconnexion programmée (Natro : Reconnect every X hours) : on quitte et on rejoint le
        serveur privé toutes les X heures, la session continue."""
        h = float(self.cfg.get("reconnect_every_h", 0))
        e = self.engine
        if (h > 0 and e and e.is_alive() and e.job is Engine.main_loop
                and time.time() >= getattr(self, "_next_reconnect", float("inf"))):
            self._next_reconnect = time.time() + h * 3600
            self.log(f"Scheduled reconnect (every {h:g} h): rejoining your private server.")
            e.finish_reason = "reconnect"
            e.stop()
        self.root.after(30000, self._reconnect_tick)

    def _engine_finished(self, e):
        self.status("Stopped")
        reason = getattr(e, "finish_reason", "")
        if ((reason == "reconnect" or (reason == "disconnected" and self.cfg.get("auto_rejoin", True)))
                and not getattr(self, "_user_stopped", False)):
            self._rejoining = True
            self._session_report_hour = getattr(e, "_report_hour", None)
            self.q.put(("call", self.rejoin))
        else:
            self._rejoins = 0

    def rejoin(self):
        """Roblox s'est déconnecté (ou a planté) : on ferme le jeu et on rejoint le serveur privé,
        puis la macro repart dès que Bee Swarm est chargé. Au plus 5 essais d'affilée."""
        if time.time() - getattr(self, "_last_rejoin", 0) > 30 * 60:
            self._rejoins = 0                    # la dernière reconnexion avait marché
        self._last_rejoin = time.time()
        self._rejoins = getattr(self, "_rejoins", 0) + 1
        if self._rejoins > 5:
            self.log("[!] Rejoined 5 times in a row without success: stopping here.")
            webhook.ping(self.cfg.get("webhook_url"), self.cfg.get("discord_user_id"),
                         "❌ Couldn't get back into Bee Swarm after 5 tries: the macro is stopped.")
            self._rejoins = 0
            return
        self.log(f"Rejoining the game (attempt {self._rejoins})…")
        mode = self.cfg.get("autolaunch", "Background")
        s = background.session()

        def worker():
            try:
                if s.running:
                    s.stop()
                else:
                    subprocess.run(["flatpak", "kill", background.SOBER], capture_output=True, timeout=20)
            except Exception:  # noqa: BLE001
                pass
            time.sleep(5)
            # coupure d'internet : on attend qu'il revienne (sans compter d'essai), jusqu'à 3 h
            told, t0 = False, time.time()
            while not internet_ok() and time.time() - t0 < 3 * 3600:
                if getattr(self, "_user_stopped", False):
                    return
                if not told:
                    told = True
                    self.q.put(("log", "No internet: waiting for it to come back before rejoining…"))
                time.sleep(15)
            if told:
                self.q.put(("log", "Internet is back: rejoining."))
                self._rejoins = max(0, self._rejoins - 1)
            self.q.put(("call", lambda: self.launch_game_then_start(
                "Window" if mode == "Off" else mode)))
        threading.Thread(target=worker, daemon=True).start()

    def launch_game_then_start(self, mode):
        """F1 alors que Roblox n'est pas ouvert : on lance le jeu, puis la macro attend qu'il soit chargé."""
        if mode == "Background" and background.check():
            self.log("[!] Background mode isn't available (" + ", ".join(background.check())
                     + "): opening Roblox in a normal window instead.")
            mode = "Window"
        if mode == "Background":
            self.log("Roblox isn't open: starting it in the background, the macro will follow.")
            self.bg_start(then=lambda: self.start(wait_for_game=True))
            return
        try:
            url = background.join_link(self.cfg.get("private_server", ""))
        except ValueError:
            url = background.BSS_URL
        self.log("Roblox isn't open: starting it, the macro will start once Bee Swarm has loaded.")
        try:
            subprocess.Popen(["flatpak", "run", background.SOBER, url], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as exc:
            self.log(f"[!] Couldn't start Roblox: {exc}")
            return
        self.start(wait_for_game=True)

    def pause(self):
        if self.engine and self.engine.is_alive():
            self.engine.toggle_pause()

    def stop(self):
        if self.listener.recording is not None:
            self.listener.stop_recording()
            self.recording_name = None
            self.log("Recording cancelled.")
        self.pending = None
        if getattr(self, "_boot_wait", False):
            self._boot_wait = False              # démarrage avec l'ordinateur : annulé
            self.log("Automatic start cancelled.")
        if self.engine and self.engine.is_alive():
            self._user_stopped = True            # arrêt voulu : pas de reconnexion automatique
            self.engine.stop()
            self.log("Stop requested.")
        self.status("Stopped")

    def natrux_focused(self):
        """La fenêtre de Natrux (ou une de ses fenêtres, comme la vue du jeu) a-t-elle le focus ?"""
        try:
            return self.root.focus_displayof() is not None
        except (KeyError, tk.TclError):         # menus déroulants de customtkinter : pas de nom Tk
            return True

    def on_hotkey(self, name):
        hk = self.cfg["hotkeys"]
        # F1 / F2 / F3 seulement (F8 et F9 servent justement pendant qu'on est dans Roblox)
        if (name in (hk["start"], hk["pause"], hk["stop"]) and self.cfg.get("hotkeys_focus_only", True)
                and not self.natrux_focused()):
            now = time.time()
            if now - getattr(self, "_hk_note", 0) > 10:
                self._hk_note = now
                self.log(f"{pretty(name)} ignored: click on the Natrux window first "
                         "(Settings → General → hotkeys only when Natrux is focused).")
            return
        if name == hk["start"]:
            self.start()
        elif name == hk["pause"]:
            self.pause()
        elif name == hk["stop"]:
            self.stop()
        elif name == hk["record_stop"] and self.listener.recording is not None:
            self._finish_record()
        elif name == hk["action"] and self.pending and not (self.engine and self.engine.is_alive()):
            _, fn = self.pending
            self.pending = None
            fn()

    # ---------------- boucle Tk ----------------
    def _set_state(self, text):
        low = text.lower()
        if "pause" in low:
            color = HONEY
        elif "stop" in low or "cancel" in low or "error" in low:
            color = RED
        elif text == "Ready":
            color = MUTED
        else:
            color = GREEN
        # en haut : un mot court (la phase complète est dans la vue du jeu, page Gather)
        if text == "Ready" or len(text) <= 14:
            short = text
        elif color == HONEY:
            short = "Paused"
        elif color == RED:
            short = "Stopped"
        else:
            short = "Running"
        self._state_color, self._state_short = color, short
        set_if_changed(self.state_dot, text_color=color)
        set_if_changed(self.state_text, text=short, text_color=MUTED if text == "Ready" else TEXT)
        if getattr(self, "live_phase", None) is not None:
            set_if_changed(self.live_phase, text=text if len(text) < 60 else text[:58] + "…")

    def set_bag(self, pct):
        if getattr(self, "_bag_shown", None) == pct or getattr(self, "bag_ring", None) is None:
            return
        self._bag_shown = pct
        self._bag_img = ctk.CTkImage(ring_image(pct), size=(BAG_RING, BAG_RING))
        self.bag_ring.configure(image=self._bag_img)
        self.stat_bag.configure(text=f"{pct}%")

    def _poll(self):
        try:
            while True:
                item = self.q.get_nowait()
                kind = item[0]
                if kind == "log":
                    self._append_log(item[1])
                elif kind == "status":
                    self._set_state(item[1])
                elif kind == "hotkey":
                    self.on_hotkey(item[1])
                elif kind == "detected":
                    _, action, keyname = item
                    self.cfg["keys"][action] = keyname
                    self.key_labels[action].configure(text=pretty(keyname))
                    self.schedule_save()
                    self.log(f"“{C.KEY_LABELS[action]}” = {pretty(keyname)}")
                    self._set_state("Ready")
                elif kind == "call":
                    item[1]()
        except queue.Empty:
            pass

        e = self.engine
        running = bool(e and e.is_alive() and e.job is Engine.main_loop)
        paused = running and e.paused
        if running != self._shown_running:
            self._shown_running = running
            if running:
                self.btn_start.pack_forget()
                self.btn_pause.pack(side="left", padx=(0, 6))
                self.btn_stop.pack(side="left")
            else:
                self.btn_pause.pack_forget()
                self.btn_stop.pack_forget()
                self.btn_start.pack(side="left")
        if paused != getattr(self, "_shown_paused", False):
            self._shown_paused = paused
            key = pretty(self.cfg["hotkeys"]["pause"])
            self.btn_pause.configure(text=f"Resume   {key}" if paused else f"Pause   {key}")
        if running and self.started_at:
            if not e.paused:
                run = int(time.time() - self.started_at)
                set_if_changed(self.stat_time, text=f"{run // 3600}:{run // 60 % 60:02d}:{run % 60:02d}")
                if e.phase:
                    self._set_state(e.phase)
            set_if_changed(self.stat_cycles, text=str(e.cycles))
            bag = e.bag_percent()
            if bag is not None:
                self.set_bag(bag)
        hs = str(self.cfg.get("hive_slot"))
        if getattr(self, "hive_seg", None) is not None and self.hive_seg.get() != hs:
            self.hive_seg.set(hs)               # ruche prise automatiquement par la macro
        self._quest_tick = getattr(self, "_quest_tick", 0) + 1
        if self._quest_tick % 4 == 0:
            self._refresh_quests()
            self._refresh_planters()
        if self._quest_tick % 8 == 0:
            self._update_honey()
        self.root.after(250, self._poll)

    def _append_log(self, msg):
        # copie dans settings/natrux.log (recommencé à chaque lancement) pour comprendre un problème
        try:
            if not hasattr(self, "_log_file"):
                os.makedirs(C.SETTINGS_DIR, exist_ok=True)
                self._log_file = open(os.path.join(C.SETTINGS_DIR, "natrux.log"), "w", encoding="utf-8")
                self._log_file.write(f"Natrux v{APP_VERSION} — {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            self._log_file.write(time.strftime("%H:%M:%S  ") + msg + "\n")
            self._log_file.flush()
        except OSError:
            pass
        self.log_box.configure(state="normal")
        self.log_box.insert("end", time.strftime("%H:%M:%S  "), "time")
        self.log_box.insert("end", msg + "\n", "warn" if msg.startswith("[!]") else None)
        lines = int(self.log_box.index("end-1c").split(".")[0])
        if lines > 4000:                              # le journal détaillé grossit vite
            self.log_box.delete("1.0", f"{lines - 3000}.0")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _startup_checks(self):
        if self.kb_error:
            self.log("[!] " + self.kb_error)
            messagebox.showwarning(APP_TITLE, self.kb_error)
        if self.listener.error:
            self.log("[!] Hotkeys disabled: " + self.listener.error)
        self.log("Welcome! Paths, patterns and settings come from Natro Macro (NatroTeam, GPL v3).")
        self.log("Start with the Hive page (hive slot, speed), then Settings → Detection → Test.")
        self.log(f"Screenshot tool detected: {Screen(self.cfg['capture_backend']).backend}")
        try:
            autostart.refresh()
        except OSError:
            pass
        if autostart.START_ARG in sys.argv:
            sys.argv.remove(autostart.START_ARG)     # pas au prochain redémarrage (thème, mise à jour)
            self._boot_start()

    def on_close(self, destroy=True):
        self._close_viewer()
        self.stop()
        self.save_now()
        self.listener.stop()
        try:
            pwcapture.shutdown()
            background.session().stop()
        except Exception:  # noqa: BLE001
            pass
        if self.kb:
            self.kb.close()
        if destroy:
            self.root.destroy()


def main():
    install_fonts()
    try:
        apply_theme(C.load().get("theme", "Ultra modern"))
    except Exception:  # noqa: BLE001
        pass
    if not single.acquire() and not take_over():
        return
    root = cursor.window(lambda: ctk.CTk(className="Natrux"))
    app = App(root)
    # fermeture demandée par un autre Natrux (take_over) : on arrête tout proprement
    signal.signal(signal.SIGTERM, lambda *_: root.after(0, app.on_close))
    root.mainloop()


def take_over():
    """Natrux est déjà ouvert : on propose de fermer l'autre (il peut aussi être resté sans fenêtre)."""
    if autostart.START_ARG in sys.argv:
        return False
    from tkinter import messagebox as mb
    root = cursor.window(lambda: tk.Tk(className="Natrux"))
    root.withdraw()
    try:
        if not mb.askyesno(APP_TITLE, "Natrux is already open.\n\nClose the other one (its macro and its "
                           "background game stop) and open a new one?", parent=root):
            return False
        if single.close_other():
            return True
        mb.showerror(APP_TITLE, "The other Natrux couldn't be closed.", parent=root)
        return False
    finally:
        root.destroy()


if __name__ == "__main__":
    main()
