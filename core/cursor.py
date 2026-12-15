"""Curseur de la souris : celui choisi dans les réglages du bureau. Les applis X11 comme Natrux le
lisent dans les ressources X, que KDE et GNOME ne mettent pas toujours à jour (nom d'un ancien thème
désinstallé, ou rien du tout) : on retombait alors sur le curseur de base du système."""
import configparser
import os
import subprocess

VARS = ("XCURSOR_THEME", "XCURSOR_SIZE")


def _installed(theme):
    if not theme or "/" in theme:
        return False
    data = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    dirs = [os.path.join(data, "icons"), os.path.expanduser("~/.icons")]
    dirs += [os.path.join(d, "icons") for d in
             (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":") if d]
    return any(os.path.isdir(os.path.join(d, theme, "cursors")) for d in dirs)


def _resources():
    """(thème, taille) annoncés aux applis X11, ou des chaînes vides."""
    try:
        from Xlib import X, display
        d = display.Display()
        try:
            p = d.screen().root.get_full_property(d.intern_atom("RESOURCE_MANAGER"), X.AnyPropertyType)
        finally:
            d.close()
        raw = p.value if p is not None else b""
        text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
    except Exception:  # noqa: BLE001
        return "", ""
    res = dict((k.strip().lower(), v.strip()) for k, _, v in (ln.partition(":") for ln in text.splitlines()))
    return res.get("xcursor.theme", ""), res.get("xcursor.size", "")


def _ini(name, section, theme, size):
    cp = configparser.ConfigParser(strict=False, interpolation=None)
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    try:
        cp.read(os.path.join(base, name), encoding="utf-8")
    except (configparser.Error, OSError, UnicodeDecodeError):
        return "", ""
    return cp.get(section, theme, fallback="").strip(), cp.get(section, size, fallback="").strip()


def _gsettings():
    out = []
    for key in ("cursor-theme", "cursor-size"):
        try:
            r = subprocess.run(["gsettings", "get", "org.gnome.desktop.interface", key],
                               capture_output=True, text=True, timeout=3)
            out.append(r.stdout.strip().strip("'\""))
        except (OSError, subprocess.SubprocessError):
            out.append("")
    return tuple(out)


def chosen():
    """(thème, taille) du bureau ; ("", "") s'il n'y a rien à corriger."""
    if _installed(os.environ.get("XCURSOR_THEME")):
        return "", ""
    res_theme, res_size = _resources()
    if _installed(res_theme):
        return "", ""
    desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").lower()
    kde = [lambda: _ini("kcminputrc", "Mouse", "cursorTheme", "cursorSize")] if "kde" in desktop else []
    for read in kde + [_gsettings, lambda: _ini("gtk-3.0/settings.ini", "Settings", "gtk-cursor-theme-name",
                                                "gtk-cursor-theme-size")]:
        theme, size = read()
        if _installed(theme):
            # la taille annoncée tient compte de l'échelle de l'écran : on la garde si elle existe
            return theme, "" if res_size.isdigit() else size if size.isdigit() else ""
    return "", ""


def window(make):
    """Crée la fenêtre principale (`make`) avec le curseur du bureau. Les variables ne restent pas :
    l'écran du jeu, lancé par Natrux, garde son curseur normal (la détection le connaît)."""
    old = {v: os.environ.get(v) for v in VARS}
    try:
        theme, size = chosen()
    except Exception:  # noqa: BLE001
        theme = size = ""
    if theme:
        os.environ["XCURSOR_THEME"] = theme
        if size:
            os.environ["XCURSOR_SIZE"] = size
    try:
        root = make()
        try:
            root.configure(cursor="left_ptr")              # charge le thème, gardé ensuite par X
            root.option_add("*Toplevel.cursor", "left_ptr")
        except Exception:  # noqa: BLE001
            pass
        return root
    finally:
        for v, val in old.items():
            if val is None:
                os.environ.pop(v, None)
            else:
                os.environ[v] = val
