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
from tkinter import filedialog, messagebox
import json

try:
    import customtkinter as ctk
except ImportError:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("Natrux", "The “customtkinter” module is missing.\n"
                         "Run install.sh again, or type:\npython3 -m pip install --user customtkinter")
    sys.exit(1)

from PIL import Image, ImageDraw, ImageTk

from core import config as C
from core import natro
from core import background, pwcapture
from core import bosses
from core import quests as Q
from core.icons import field_icon
from core.inputs import InputListener, VirtualKeyboard, pretty
from core.macro import Engine
from core.screen import BACKENDS, BagMeter, Screen
from core.vision import Vision

APP_TITLE = "Natrux"
APP_VERSION = "1.1"
APP_AUTHOR = "Nezz27"
ICON_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.png")


def app_icon():
    """Logo de l'application (assets/icon.png), ou l'hexagone dessiné si le fichier manque."""
    try:
        return Image.open(ICON_FILE).convert("RGBA")
    except OSError:
        return hexagon(256, HONEY, ON_HONEY)

# ---------- Palette ----------
BG = "#121216"
SIDEBAR = "#18181d"
CARD = "#202027"
CARD_2 = "#2a2a33"
BORDER = "#30303a"
HONEY = "#f5b301"
HONEY_HOVER = "#ffc832"
HONEY_DARK = "#3a2d08"
TEXT = "#f1f1f4"
MUTED = "#8d8d9a"
GREEN = "#30d158"
GREEN_BG = "#13301c"
RED = "#ff5a52"
RED_BG = "#3a1715"
ON_HONEY = "#1b1405"
SEL = "#8a6500"
SEL_HOVER = "#a37800"
GOLD_BG = "#3a2d08"


def font(size=13, bold=False):
    return ctk.CTkFont(size=size, weight="bold" if bold else "normal")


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
class Card(ctk.CTkFrame):
    def __init__(self, master, title=None, subtitle=None, **kw):
        super().__init__(master, fg_color=CARD, corner_radius=14, border_width=1,
                         border_color=BORDER, **kw)
        self.body = self
        if title:
            head = ctk.CTkFrame(self, fg_color="transparent")
            head.pack(fill="x", padx=18, pady=(14, 0))
            ctk.CTkLabel(head, text=title, font=font(15, True), text_color=TEXT).pack(anchor="w")
            if subtitle:
                ctk.CTkLabel(head, text=subtitle, font=font(12), text_color=MUTED,
                             justify="left", wraplength=760).pack(anchor="w")
            self.body = ctk.CTkFrame(self, fg_color="transparent", height=1)
            self.body.pack(fill="x", padx=18, pady=(10, 16))


class Stepper(ctk.CTkFrame):
    """Champ numérique « − valeur + » relié à container[key]."""

    def __init__(self, master, container, key, lo, hi, step=1, cast=int, on_change=None, width=64, bg=CARD_2):
        super().__init__(master, fg_color=bg, corner_radius=8)
        self.container, self.key = container, key
        self.lo, self.hi, self.step, self.cast = lo, hi, step, cast
        self.on_change = on_change
        btn = dict(width=28, height=28, corner_radius=7, fg_color="transparent",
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


def label(master, text, size=13, color=MUTED, bold=False, **kw):
    return ctk.CTkLabel(master, text=text, font=font(size, bold), text_color=color, **kw)


def small_button(master, text, command, primary=False, danger=False, width=96, bg=CARD_2):
    if primary:
        colors = dict(fg_color=HONEY, hover_color=HONEY_HOVER, text_color=ON_HONEY)
    elif danger:
        colors = dict(fg_color="transparent", hover_color=RED_BG, text_color=RED,
                      border_width=1, border_color="#5a2523")
    else:
        colors = dict(fg_color=bg, hover_color=BORDER, text_color=TEXT)
    return ctk.CTkButton(master, text=text, command=command, width=width, height=30,
                         corner_radius=8, font=font(12, True), **colors)


# =====================================================================
#  Application
# =====================================================================
class App:
    PAGES = [
        ("gather", "Gather", "Fields, patterns and sprinklers — Natro settings"),
        ("hive", "Hive", "Hive slot, movement, gear"),
        ("collect", "Collect/Kill", "Clock, dispensers, bosses and your own collectibles"),
        ("boost", "Boost", "Field boosters and hotbar items"),
        ("quests", "Quests", "Repeatable quests: Black Bear, Polar Bear, Bucko Bee, Riley Bee"),
        ("beesmas", "Beesmas", "Beesmas collectibles — coming soon"),
        ("paths", "Paths", "Built-in Natro paths and custom paths"),
        ("settings", "Settings", "General, detection, background mode, log and about"),
    ]

    def __init__(self, root):
        self.root = root
        self.cfg = C.load()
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

        self._build()
        self.show_page("gather")
        self.refresh_paths()
        self.root.after(100, self._poll)
        self.root.after(1500, self._startup_checks)
        self.root.after(1000, self._preview_tick)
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
        var = tk.BooleanVar(value=bool(container.get(key)))

        def changed():
            container[key] = bool(var.get())
            self.schedule_save()
            if command:
                command()
        return ctk.CTkSwitch(master, text=text, variable=var, onvalue=True, offvalue=False,
                             width=100 if text else 44,
                             command=changed, progress_color=HONEY, button_color=TEXT,
                             button_hover_color="#ffffff", fg_color=BORDER, text_color=TEXT,
                             font=font(13))

    def option(self, master, container, key, values, width=150, command=None):
        var = tk.StringVar(value=container[key])

        def changed(value):
            container[key] = value
            self.schedule_save()
            if command:
                command()
        return ctk.CTkOptionMenu(master, values=values, variable=var, command=changed, width=width,
                                 height=30, corner_radius=8, fg_color=CARD_2, button_color=BORDER,
                                 button_hover_color="#3c3c48", text_color=TEXT, font=font(13),
                                 dropdown_fg_color=CARD_2, dropdown_hover_color=BORDER,
                                 dropdown_text_color=TEXT, dropdown_font=font(13))

    def stepper(self, master, container, key, lo, hi, step=1, cast=int, width=56, bg=CARD_2):
        return Stepper(master, container, key, lo, hi, step, cast, self.schedule_save, width, bg)

    def add_badge(self, master, key):
        b = Badge(master)
        self.badges.setdefault(key, []).append(b)
        return b

    # ---------------- structure ----------------
    def _build(self):
        ctk.set_appearance_mode("dark")
        self.root.title(f"{APP_TITLE} v{APP_VERSION}")
        self.root.geometry("1180x760")
        self.root.minsize(1060, 680)
        self.root.configure(fg_color=BG)
        try:
            self._icon_photo = ImageTk.PhotoImage(app_icon().resize((128, 128), Image.LANCZOS))
            self.root.iconphoto(True, self._icon_photo)
        except tk.TclError:
            pass

        # ---- barre latérale ----
        side = ctk.CTkFrame(self.root, fg_color=SIDEBAR, corner_radius=0, width=230)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        brand = ctk.CTkFrame(side, fg_color="transparent")
        brand.pack(fill="x", padx=20, pady=(20, 14))
        logo = ctk.CTkImage(app_icon(), size=(40, 40))
        ctk.CTkLabel(brand, image=logo, text="").pack(side="left")
        names = ctk.CTkFrame(brand, fg_color="transparent")
        names.pack(side="left", padx=12)
        label(names, "Natrux", 18, TEXT, True).pack(anchor="w")
        label(names, f"v{APP_VERSION} · Linux", 12).pack(anchor="w")

        dot = ctk.CTkImage(hexagon(28, HONEY), size=(9, 9))
        dot_off = ctk.CTkImage(hexagon(28, "#4a4a55"), size=(9, 9))
        self._dots = (dot, dot_off)
        for key, title, _ in self.PAGES:
            b = ctk.CTkButton(side, text=f"   {title}", anchor="w", height=36, corner_radius=10,
                              image=dot_off, compound="left", font=font(14, True),
                              fg_color="transparent", hover_color=CARD, text_color=MUTED,
                              command=lambda k=key: self.show_page(k))
            b.pack(fill="x", padx=14, pady=1)
            self.nav_buttons[key] = b

        hk = self.cfg["hotkeys"]
        foot = ctk.CTkFrame(side, fg_color=CARD, corner_radius=12)
        foot.pack(side="bottom", fill="x", padx=14, pady=10)
        label(foot, "Hotkeys", 12, TEXT, True).pack(anchor="w", padx=14, pady=(10, 4))
        for k, t in [("start", "Start"), ("pause", "Pause"), ("stop", "Stop"),
                     ("action", "Run action"), ("record_stop", "Stop recording")]:
            row = ctk.CTkFrame(foot, fg_color="transparent")
            row.pack(fill="x", padx=14, pady=1)
            ctk.CTkLabel(row, text=pretty(hk[k]), width=34, height=20, corner_radius=5,
                         fg_color=CARD_2, text_color=HONEY, font=font(11, True)).pack(side="left")
            label(row, t, 12).pack(side="left", padx=8)
        ctk.CTkFrame(foot, fg_color="transparent", height=8).pack()

        # ---- zone principale ----
        main = ctk.CTkFrame(self.root, fg_color=BG, corner_radius=0)
        main.pack(side="left", fill="both", expand=True)

        header = ctk.CTkFrame(main, fg_color="transparent")
        header.pack(fill="x", padx=28, pady=(24, 0))
        titles = ctk.CTkFrame(header, fg_color="transparent")
        titles.pack(side="left")
        self.page_title = label(titles, "", 26, TEXT, True)
        self.page_title.pack(anchor="w")
        self.page_sub = label(titles, "", 13)
        self.page_sub.pack(anchor="w")

        controls = ctk.CTkFrame(header, fg_color="transparent")
        controls.pack(side="right")
        self.ic_play = icon("play", ON_HONEY)
        self.ic_play_light = icon("play", TEXT)
        self.ic_pause = icon("pause", TEXT)
        self.btn_start = ctk.CTkButton(controls, text="Start", image=self.ic_play, compound="left",
                                       command=self.start, width=140,
                                       height=42, corner_radius=12, font=font(14, True),
                                       fg_color=HONEY, hover_color=HONEY_HOVER, text_color=ON_HONEY)
        self.btn_start.pack(side="left", padx=4)
        self.btn_pause = ctk.CTkButton(controls, text="Pause", image=self.ic_pause, compound="left",
                                       command=self.pause, width=130,
                                       height=42, corner_radius=12, font=font(14, True),
                                       fg_color=CARD_2, hover_color=BORDER, text_color=TEXT)
        self.btn_pause.pack(side="left", padx=4)
        ctk.CTkButton(controls, text="Stop", image=icon("stop", RED), compound="left",
                      command=self.stop, width=130, height=42,
                      corner_radius=12, font=font(14, True), fg_color="transparent",
                      hover_color=RED_BG, text_color=RED, border_width=1,
                      border_color="#5a2523").pack(side="left", padx=4)

        # ---- cartes de statut ----
        stats = ctk.CTkFrame(main, fg_color="transparent")
        stats.pack(fill="x", padx=28, pady=(18, 6))
        for i in range(4):
            stats.grid_columnconfigure(i, weight=1 if i else 2, uniform="s")

        def stat_card(col, title):
            card = ctk.CTkFrame(stats, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)
            card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 0))
            label(card, title.upper(), 11, MUTED, True).pack(anchor="w", padx=16, pady=(12, 0))
            return card

        c = stat_card(0, "Status")
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(2, 12))
        self.state_dot = ctk.CTkLabel(row, text="●", font=font(16), text_color=MUTED, width=18)
        self.state_dot.pack(side="left")
        self.state_text = label(row, "Ready", 15, TEXT, True, anchor="w")
        self.state_text.pack(side="left", padx=6, fill="x", expand=True)
        self.stat_time = label(stat_card(1, "Time"), "0:00:00", 20, TEXT, True)
        self.stat_time.pack(anchor="w", padx=16, pady=(0, 10))
        self.stat_cycles = label(stat_card(2, "Cycles"), "0", 20, TEXT, True)
        self.stat_cycles.pack(anchor="w", padx=16, pady=(0, 10))
        c = stat_card(3, "Bag")
        self.stat_bag = label(c, "—", 20, TEXT, True)
        self.stat_bag.pack(anchor="w", padx=16)
        self.bag_bar = ctk.CTkProgressBar(c, height=6, corner_radius=3, progress_color=CARD_2, fg_color=CARD_2)
        self.bag_bar.set(0)
        self.bag_bar.pack(fill="x", padx=16, pady=(4, 14))

        # ---- pages ----
        self.content = ctk.CTkFrame(main, fg_color="transparent")
        self.content.pack(fill="both", expand=True, padx=16, pady=(6, 16))
        builders = {
            "gather": self._page_gather, "hive": self._page_hive,
            "collect": self._page_collect,
            "boost": lambda p: (self._page_boost(p), self._page_hotbar(p)),
            "quests": self._page_quests, "beesmas": self._page_beesmas,
            "paths": self._page_paths, "settings": self._page_settings,
        }
        self.scrollables = []
        for key, _, _ in self.PAGES:
            if key == "settings":
                frame = ctk.CTkFrame(self.content, fg_color="transparent")
            else:
                frame = self.scroll_frame(self.content)
            builders[key](frame)
            self.pages[key] = frame
        self.current_page = None
        self._wheel_acc = 0.0
        # Molette : CustomTkinter n'écoute que <Button-4>/<Button-5> sous Linux, alors que
        # Tk 8.7/9 (Python 3.13+ sur Fedora/Nobara) envoie <MouseWheel> : les pages ne
        # défilaient pas. On gère les deux nous-mêmes (remplace les gestionnaires de CTk).
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.root.bind_all(seq, self._on_wheel)

    def scroll_frame(self, master):
        f = ctk.CTkScrollableFrame(master, fg_color="transparent", scrollbar_button_color=CARD_2,
                                   scrollbar_button_hover_color=BORDER)
        self.scrollables.append(f)
        return f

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
        for k, f in self.pages.items():
            f.pack_forget()
        self.pages[key].pack(fill="both", expand=True)
        for k, b in self.nav_buttons.items():
            active = k == key
            b.configure(fg_color=CARD if active else "transparent",
                        text_color=TEXT if active else MUTED,
                        image=self._dots[0] if active else self._dots[1])
        _, title, sub = next(p for p in self.PAGES if p[0] == key)
        self.page_title.configure(text=title)
        self.page_sub.configure(text=sub)

    # ---------------- page Récolte ----------------
    def segmented(self, master, container, key, values, command=None, cast=str, width=None, labels=None):
        # labels : texte affiché pour chaque valeur enregistrée (ex. {"off": "Off"})
        labels = {str(k): v for k, v in (labels or {}).items()}
        to_value = {labels.get(str(v), str(v)): str(v) for v in values}
        var = tk.StringVar(value=labels.get(str(container[key]), str(container[key])))

        def changed(shown):
            container[key] = cast(to_value.get(shown, shown))
            self.schedule_save()
            if command:
                command()
        kw = {"width": width} if width else {}
        return ctk.CTkSegmentedButton(master, values=list(to_value), variable=var, command=changed,
                                      height=30, corner_radius=8, fg_color=CARD_2, selected_color=SEL,
                                      selected_hover_color=SEL_HOVER, unselected_color=CARD_2,
                                      unselected_hover_color=BORDER, text_color=TEXT, font=font(12, True), **kw)

    def _page_gather(self, page):
        self.gather_page = page
        self._render_gather()

    def _render_gather(self):
        page = self.gather_page
        for w in page.winfo_children():
            w.destroy()
        self.badges = {k: v for k, v in self.badges.items() if k[0] != "slot"}
        for i, slot in enumerate(self.cfg["field_slots"]):
            card = ctk.CTkFrame(page, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)
            card.pack(fill="x", padx=12, pady=6)
            head = ctk.CTkFrame(card, fg_color="transparent")
            head.pack(fill="x", padx=18, pady=(14, 8))
            ctk.CTkLabel(head, text=str(i + 1), width=30, height=30, corner_radius=9, fg_color=HONEY_DARK,
                         text_color=HONEY, font=font(14, True)).pack(side="left")
            label(head, f"Field {i + 1}", 15, TEXT, True).pack(side="left", padx=(10, 14))
            ctk.CTkLabel(head, text="", image=ctk.CTkImage(field_icon(slot["field"], 96), size=(30, 30))
                         ).pack(side="left", padx=(0, 8))
            menu = self.option(head, slot, "field", C.FIELDS, 170,
                               command=lambda i=i: self._field_changed(i))
            menu.pack(side="left")
            self._field_menu_icons(menu)
            self.add_badge(head, ("slot", i)).pack(side="left", padx=12)
            self.switch(head, slot, "enabled", "Enabled").pack(side="right")
            small_button(head, "Natro defaults", lambda i=i: self._field_changed(i), width=110).pack(side="right", padx=12)

            body = ctk.CTkFrame(card, fg_color="transparent")
            body.pack(fill="x", padx=18, pady=(0, 6))
            cells = [
                ("Pattern", lambda m: self.option(m, slot, "pattern", natro.PATTERNS, 140)),
                ("Size", lambda m: self.segmented(m, slot, "size", list(natro.SIZES))),
                ("Width", lambda m: self.stepper(m, slot, "width", 1, 9)),
                ("Max time (min)", lambda m: self.stepper(m, slot, "gather_minutes", 1, 240)),
                ("Bag full at (%)", lambda m: self.stepper(m, slot, "bag_percent", 10, 100, 5)),
            ]
            for col, (title, make) in enumerate(cells):
                cell = ctk.CTkFrame(body, fg_color="transparent")
                cell.grid(row=0, column=col, sticky="w", padx=(0, 20), pady=(0, 10))
                label(cell, title, 12).pack(anchor="w", pady=(0, 4))
                make(cell).pack(anchor="w")
            cells2 = [
                ("Sprinkler", lambda m: self.option(m, slot, "sprinkler_loc", natro.SPRINKLER_LOCS, 140)),
                ("Distance", lambda m: self.stepper(m, slot, "sprinkler_dist", 1, 10)),
                ("Camera", lambda m: self.segmented(m, slot, "rotate_dir", natro.ROTATE_DIRS)),
                ("Turns", lambda m: self.stepper(m, slot, "rotate_times", 1, 4)),
                ("Return", lambda m: self.segmented(m, slot, "return_type", natro.RETURN_TYPES)),
            ]
            for col, (title, make) in enumerate(cells2):
                cell = ctk.CTkFrame(body, fg_color="transparent")
                cell.grid(row=1, column=col, sticky="w", padx=(0, 20), pady=(0, 10))
                label(cell, title, 12).pack(anchor="w", pady=(0, 4))
                make(cell).pack(anchor="w")
            toggles = ctk.CTkFrame(card, fg_color="transparent")
            toggles.pack(fill="x", padx=18, pady=(0, 16))
            self.switch(toggles, slot, "shiftlock", "Shift lock").pack(side="left", padx=(0, 26))
            self.switch(toggles, slot, "invert_fb", "Invert forward/back").pack(side="left", padx=(0, 26))
            self.switch(toggles, slot, "invert_lr", "Invert left/right").pack(side="left")
        tip = Card(page, "Just like Natro", (
            "Changing the field reloads Natro's settings for that field (pattern, sprinkler, camera…). "
            "Cycle: reset → Natro path to the field → sprinkler → pattern on loop (mouse held) "
            "until the time limit or a full bag → walk back (or reset) → convert."))
        tip.pack(fill="x", padx=12, pady=6)
        self.refresh_paths()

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

    def _field_changed(self, i):
        slot = self.cfg["field_slots"][i]
        self.cfg["field_slots"][i] = C.field_slot_from_defaults(slot["field"], slot["enabled"])
        self.schedule_save()
        self.root.after(10, self._render_gather)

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
        self.stepper(move.body, self.cfg, "move_speed", 10, 100, 0.1, float, 64).pack(anchor="w", pady=(6, 14))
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
        card = Card(page, "Natro collectibles", "Done between two gathers once their cooldown is over.")
        card.pack(fill="x", padx=12, pady=6)
        grid = card.body
        for c in range(2):
            grid.grid_columnconfigure(c, weight=1, uniform="c")
        for i, (cid, name, cooldown) in enumerate(natro.COLLECTS):
            st = self.cfg["collects"].setdefault(cid, {"enabled": False, "last": 0})
            tile = ctk.CTkFrame(grid, fg_color=CARD_2, corner_radius=10)
            tile.grid(row=i // 2, column=i % 2, sticky="nsew", padx=4, pady=4)
            self.switch(tile, st, "enabled", "").pack(side="left", padx=(12, 4), pady=10)
            label(tile, name, 13, TEXT, True).pack(side="left")
            h = cooldown // 3600
            label(tile, f"{h} h" if h else f"{cooldown // 60} min", 12).pack(side="right", padx=14)

        self._bosses_card(page)

        self.collect_card = Card(page, "My collectibles (recorded paths)", (
            "For something Natro doesn't handle: record the path from your hive and press E "
            "once you get there, while recording."))
        self.collect_card.pack(fill="x", padx=12, pady=6)
        self.collect_rows = ctk.CTkFrame(self.collect_card.body, fg_color="transparent", height=1)
        self.collect_rows.pack(fill="x")
        self._fill_collects()
        add = ctk.CTkFrame(self.collect_card.body, fg_color="transparent")
        add.pack(fill="x", pady=(10, 0))
        self.new_collect = ctk.CTkEntry(add, width=260, height=32, corner_radius=8,
                                        placeholder_text="Collectible name", fg_color=CARD_2,
                                        border_color=BORDER, text_color=TEXT)
        self.new_collect.pack(side="left")
        small_button(add, "+ Add", self._add_collect, primary=True).pack(side="left", padx=8)

    def _page_boost(self, page):
        boost = Card(page, "Field boosters", "Uses the booster, then goes gathering (45 min cooldown).")
        boost.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(boost.body, fg_color="transparent")
        row.pack(fill="x")
        for bid, name, _, _ in natro.BOOSTERS:
            st = self.cfg["boosters"].setdefault(bid, {"enabled": False, "last": 0})
            tile = ctk.CTkFrame(row, fg_color=CARD_2, corner_radius=10)
            tile.pack(side="left", padx=4, expand=True, fill="x")
            self.switch(tile, st, "enabled", "").pack(side="left", padx=(12, 4), pady=10)
            label(tile, name, 13, TEXT, True).pack(side="left", padx=(0, 12))

    def _bosses_card(self, page):
        card = Card(page, "Bosses", (
            "Like Natro. The macro finds bosses by their health bar, so this needs screen detection. "
            "Amulet choices (King Beetle, Shell) are left for you."))
        card.pack(fill="x", padx=12, pady=6)
        body = card.body
        mondo = ctk.CTkFrame(body, fg_color=CARD_2, corner_radius=10)
        mondo.pack(fill="x", pady=4)
        top = ctk.CTkFrame(mondo, fg_color="transparent")
        top.pack(fill="x", padx=12, pady=(10, 4))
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
            tile = ctk.CTkFrame(grid, fg_color=CARD_2, corner_radius=10)
            tile.grid(row=0, column=i, sticky="nsew", padx=4, pady=4)
            line = ctk.CTkFrame(tile, fg_color="transparent")
            line.pack(fill="x", padx=(12, 8), pady=(10, 0))
            self.switch(line, st, "enabled", "").pack(side="left", padx=(0, 4))
            label(line, name, 13, TEXT, True).pack(side="left")
            label(tile, when[bid], 12).pack(anchor="w", padx=14, pady=(2, 10))
            if bid == "stump_snail":
                r = ctk.CTkFrame(tile, fg_color="transparent")
                r.pack(anchor="w", padx=12, pady=(0, 10))
                label(r, "Fight", 12).pack(side="left", padx=(0, 6))
                self.stepper(r, self.cfg, "snail_mins", 0, 240, 5, int, 48, bg=BG).pack(side="left")
                label(r, "min / try", 11).pack(side="left", padx=6)
                label(tile, "0 = until it's dead", 11).pack(anchor="w", padx=14, pady=(0, 10))

    def _page_beesmas(self, page):
        card = Card(page, "Beesmas — coming soon", (
            "The macro will do the Beesmas collectibles like Natro, between two gathers once their "
            "cooldown is over."))
        card.pack(fill="x", padx=12, pady=6)
        grid = card.body
        for c in range(3):
            grid.grid_columnconfigure(c, weight=1, uniform="x")
        items = ["Stockings", "Beesmas Feast", "Gingerbread House", "Snow Machine", "Candles",
                 "Samovar", "Lid Art", "Gummy Beacon", "Honey Wreath", "Winter Memory Match",
                 "Robo Bear Party"]
        for i, name in enumerate(items):
            tile = ctk.CTkFrame(grid, fg_color=CARD_2, corner_radius=10)
            tile.grid(row=i // 3, column=i % 3, sticky="nsew", padx=4, pady=4)
            label(tile, name, 12, MUTED, True).pack(side="left", padx=12, pady=8)
            label(tile, "soon", 11, HONEY).pack(side="right", padx=10)

    def _fill_collects(self):
        for w in self.collect_rows.winfo_children():
            w.destroy()
        for c in self.cfg["custom_collects"]:
            row = ctk.CTkFrame(self.collect_rows, fg_color=CARD_2, corner_radius=10)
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
            tile = ctk.CTkFrame(grid, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)
            tile.grid(row=i // 2, column=i % 2, padx=6, pady=6, sticky="nsew")
            top = ctk.CTkFrame(tile, fg_color="transparent")
            top.pack(fill="x", padx=16, pady=(14, 4))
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
            ("Gather time per trip (min)", lambda m: self.stepper(m, self.cfg, "quest_gather_mins", 1, 60)),
            ("Return", lambda m: self.segmented(m, self.cfg, "quest_return", ["Walk", "Reset"])),
        ]:
            cell = ctk.CTkFrame(row, fg_color="transparent")
            cell.pack(side="left", padx=(0, 26))
            label(cell, title, 12).pack(anchor="w", pady=(0, 4))
            make(cell).pack(anchor="w")
        label(opts.body, "Monster objectives: the macro gathers in that monster's field so your bees fight it. "
                         "Not supported yet: feeding bees and the Ant Challenge (those quests wait).",
              11, justify="left", wraplength=760).pack(anchor="w", pady=(12, 0))
        self._refresh_quests()

    def _refresh_quests(self):
        for giver, lab in getattr(self, "quest_labels", {}).items():
            st = self.cfg["quests"].get(giver, {})
            text = st.get("progress") or ("Not checked yet" if st.get("enabled") else "Off")
            if lab.cget("text") != text:
                lab.configure(text=text, text_color=TEXT if st.get("enabled") else MUTED)

    # ---------------- page Objets ----------------
    def _page_hotbar(self, page):
        card = Card(page, "Hotbar", (
            "Enabled slots are used while gathering (boosts, Glitter, etc.). "
            "Slot 1 is reserved for the sprinkler."))
        card.pack(fill="x", padx=12, pady=6)
        grid = card.body
        for i, item in enumerate(self.cfg["hotbar"]):
            tile = ctk.CTkFrame(grid, fg_color=CARD_2, corner_radius=12)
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
        info = Card(page, "Built-in Natro paths", (
            "Every field already has its Natro paths (there and back): nothing to record. "
            "“Test” resets, goes to the field, then comes back to the hive (F8 in Roblox). "
            "If a path fails for you, record your own: it will be used instead "
            "(click “Record”, F8 in Roblox, walk to the field, F9)."))
        info.pack(fill="x", padx=12, pady=6)
        grid = ctk.CTkFrame(page, fg_color="transparent")
        grid.pack(fill="x", padx=6, pady=4)
        cols = 3
        for i in range(cols):
            grid.grid_columnconfigure(i, weight=1, uniform="p")
        for i, name in enumerate(C.FIELDS):
            tile = ctk.CTkFrame(grid, fg_color=CARD, corner_radius=12, border_width=1, border_color=BORDER)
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
        top = ctk.CTkFrame(page, fg_color="transparent")
        top.pack(fill="x", padx=6)
        top.grid_columnconfigure((0, 1), weight=1, uniform="r")

        game = Card(top, "Game")
        game.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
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

        disc = Card(top, "Discord")
        disc.grid(row=0, column=1, sticky="nsew", padx=6, pady=6)
        label(disc.body, "Webhook (optional)", 13, TEXT, True).pack(anchor="w")
        label(disc.body, "Status messages: start, each cycle, stop", 11).pack(anchor="w")
        entry = ctk.CTkEntry(disc.body, height=32, corner_radius=8, fg_color=CARD_2,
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

        io = Card(page, "Import / export settings", (
            "Save all your macro settings to a file (backup, or to share your setup), or load them back. "
            "Your Discord webhook and private server link are only included if you say so."))
        io.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(io.body, fg_color="transparent")
        row.pack(fill="x")
        small_button(row, "Export settings…", self.export_settings, primary=True, width=150).pack(side="left")
        small_button(row, "Import settings…", self.import_settings, width=150).pack(side="left", padx=8)

        keys = Card(page, "Game keys", (
            "If your character goes the wrong way, click “Detect”, then press the "
            "key you actually use in Roblox."))
        keys.pack(fill="x", padx=12, pady=6)
        grid = keys.body
        for c in range(4):
            grid.grid_columnconfigure(c, weight=1, uniform="k")
        for i, (action, title) in enumerate(C.KEY_LABELS.items()):
            tile = ctk.CTkFrame(grid, fg_color=CARD_2, corner_radius=10)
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
            ("Game resolution", lambda m: self.option(m, self.cfg, "bg_resolution",
                                                      ["1280x720", "1600x900", "1920x1080", "2560x1440"], 130)),
        ]:
            cell = ctk.CTkFrame(row, fg_color="transparent")
            cell.pack(side="left", padx=(0, 26))
            label(cell, title, 12).pack(anchor="w", pady=(0, 4))
            make(cell).pack(anchor="w")
        sws = ctk.CTkFrame(row, fg_color="transparent")
        sws.pack(side="left", pady=(18, 0))
        self.switch(sws, self.cfg, "bg_visible", "Show the game window").pack(side="left", padx=(0, 20))
        self.switch(sws, self.cfg, "bg_join", "Join Bee Swarm automatically").pack(side="left")
        al = ctk.CTkFrame(bg.body, fg_color="transparent")
        al.pack(fill="x", pady=(12, 0))
        label(al, "F1 when Roblox isn't open: start it", 12).pack(side="left", padx=(0, 10))
        self.segmented(al, self.cfg, "autolaunch", ["Background", "Window", "Off"]).pack(side="left")
        label(bg.body, "Private server link (optional)", 12).pack(anchor="w", pady=(12, 4))
        ps = ctk.CTkEntry(bg.body, height=32, corner_radius=8, fg_color=CARD_2, border_color=BORDER,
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
        small_button(btns, "Stop", self.bg_stop, danger=True, width=80).pack(side="left", padx=8)
        self.bg_info = label(btns, "Off", 12)
        self.bg_info.pack(side="left", padx=12)


    def _page_settings(self, page):
        tv = ctk.CTkTabview(page, fg_color=BG, corner_radius=0, anchor="w",
                            segmented_button_fg_color=CARD_2, segmented_button_selected_color=SEL,
                            segmented_button_selected_hover_color=SEL_HOVER,
                            segmented_button_unselected_color=CARD_2,
                            segmented_button_unselected_hover_color=BORDER, text_color=TEXT)
        tv.pack(fill="both", expand=True)
        try:
            tv._segmented_button.configure(font=font(13, True), height=32)
        except (AttributeError, ValueError):
            pass
        self.settings_tabs = tv
        for name, build in [("General", self._settings_general), ("Detection", self._settings_detection),
                            ("Background", self._settings_background), ("Log", self._page_log),
                            ("About", self._page_about)]:
            tab = tv.add(name)
            if name == "Log":
                frame = ctk.CTkFrame(tab, fg_color="transparent")
            else:
                frame = self.scroll_frame(tab)
            frame.pack(fill="both", expand=True)
            build(frame)
        tv.set("General")

    def open_settings(self, tab):
        self.show_page("settings")
        self.settings_tabs.set(tab)
        # CTkTabview masque les autres onglets 100 ms après un changement : si deux changements
        # se suivent de près, il peut masquer le bon. On ré-affiche l'onglet voulu juste après.
        self.root.after(160, lambda: self.settings_tabs.set(tab))

    def detect_key(self, action):
        self.log(f"Press the key you use in the game for “{C.KEY_LABELS[action]}”…")
        self.status("Waiting for a key…")
        self.key_labels[action].configure(text="…")
        self.listener.capture_next = lambda name: self.q.put(("detected", action, name))

    # ---------------- page Journal ----------------
    def _page_log(self, page):
        card = ctk.CTkFrame(page, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)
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
        box = ctk.CTkTextbox(page, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER,
                             text_color=TEXT, font=ctk.CTkFont(family="DejaVu Sans Mono", size=12),
                             wrap="word")
        box.pack(fill="both", expand=True, padx=12, pady=6)
        box.tag_config("time", foreground=MUTED)
        box.tag_config("warn", foreground=HONEY)
        box.configure(state="disabled")
        self.log_box = box

    # ---------------- page À propos ----------------
    def _page_about(self, page):
        head = ctk.CTkFrame(page, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)
        head.pack(fill="x", padx=12, pady=6)
        row = ctk.CTkFrame(head, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=22)
        ctk.CTkLabel(row, image=ctk.CTkImage(app_icon(), size=(88, 88)), text="").pack(side="left")
        names = ctk.CTkFrame(row, fg_color="transparent")
        names.pack(side="left", padx=20)
        label(names, APP_TITLE, 26, TEXT, True).pack(anchor="w")
        label(names, f"Version {APP_VERSION} · Bee Swarm Simulator macro for Linux", 13).pack(anchor="w")
        label(names, f"Made by {APP_AUTHOR}, with Claude (Anthropic)", 15, HONEY, True).pack(anchor="w", pady=(10, 0))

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

    # ---------------- aperçu du jeu (mode arrière-plan) ----------------
    def _preview_tick(self):
        s = background.session()
        if (s.ready and getattr(self, "current_page", None) == "settings"
                and self.settings_tabs.get() == "Log" and not self._preview_busy):
            self._preview_busy = True

            def worker():
                img, err = None, None
                try:
                    img = s.capture.grab().convert("RGB")
                    img.thumbnail((640, 360))
                except Exception as exc:  # noqa: BLE001
                    err = f"{type(exc).__name__}: {exc}"
                self.q.put(("call", lambda: self._show_preview(img, err)))
            threading.Thread(target=worker, daemon=True).start()
        elif not s.ready and self._preview_on:
            self._preview_on = False
            self.preview_img.pack_forget()
            self.preview.pack(padx=12, pady=8)
        self.root.after(1000, self._preview_tick)

    def _preview_error(self, err):
        if err not in self._preview_errors:          # chaque erreur une seule fois dans le Log
            self._preview_errors.add(err)
            self.log(f"[!] Live game view: {err}")

    def _show_preview(self, img, err=None):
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

    # ---------------- trajets ----------------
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
        try:
            w, h = (int(v) for v in self.cfg.get("bg_resolution", "1280x720").split("x"))
        except ValueError:
            w, h = 1280, 720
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

    def arm_reset_test(self):
        if self._busy() or not self._need_kb():
            return
        self.pending = ("test the reset", lambda: self._run_job(
            lambda e: e.reset_character(convert=False), "Reset test"))
        self.log("Go to Roblox and press F8: reset, then camera alignment. "
                 "At the end, the camera should face away from your hive.")
        self.status("F8 in Roblox to test the reset")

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
        self.started_at = time.time()
        self.log("Starting the macro.")
        self.engine = Engine(self.cfg, self.input_dev(), self.make_screen(), self.log,
                             self.status, on_finish=lambda e: self.status("Stopped"),
                             save_cfg=lambda: self.q.put(("call", self.save_now)),
                             wait_for_game=wait_for_game)
        self.engine.start()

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
        if self.engine and self.engine.is_alive():
            self.engine.stop()
            self.log("Stop requested.")
        self.status("Stopped")

    def on_hotkey(self, name):
        hk = self.cfg["hotkeys"]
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
        self.state_dot.configure(text_color=color)
        self.state_text.configure(text=text if len(text) < 46 else text[:44] + "…")

    def set_bag(self, pct):
        self.stat_bag.configure(text=f"{pct} %")
        self.bag_bar.configure(progress_color=HONEY if pct > 0 else CARD_2)
        self.bag_bar.set(pct / 100)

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
        if paused != getattr(self, "_shown_paused", False):
            self._shown_paused = paused
            self.btn_pause.configure(text="Resume" if paused else "Pause",
                                     image=self.ic_play_light if paused else self.ic_pause)
        if running and self.started_at:
            if not e.paused:
                run = int(time.time() - self.started_at)
                self.stat_time.configure(text=f"{run // 3600}:{run // 60 % 60:02d}:{run % 60:02d}")
                if e.phase:
                    self._set_state(e.phase)
            self.stat_cycles.configure(text=str(e.cycles))
            bag = e.bag_percent()
            if bag is not None:
                self.set_bag(bag)
        hs = str(self.cfg.get("hive_slot"))
        if getattr(self, "hive_seg", None) is not None and self.hive_seg.get() != hs:
            self.hive_seg.set(hs)               # ruche prise automatiquement par la macro
        self._quest_tick = getattr(self, "_quest_tick", 0) + 1
        if self._quest_tick % 4 == 0:
            self._refresh_quests()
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

    def on_close(self, destroy=True):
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
    root = ctk.CTk(className="Natrux")
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
