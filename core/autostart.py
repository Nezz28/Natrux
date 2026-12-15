"""Lancer Natrux à l'ouverture de la session : un fichier .desktop dans ~/.config/autostart
(lu par KDE, GNOME, etc.). C'est ce fichier qui fait foi, pas un réglage à part."""
import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                    "autostart", "natrux.desktop")
START_ARG = "--start"                    # lance aussi la macro


def _quote(path):
    """Chemin pour la ligne Exec (règles des fichiers .desktop)."""
    for ch in '\\"`$':
        path = path.replace(ch, "\\" + ch)
    return '"' + path.replace("\\", "\\\\").replace("%", "%%") + '"'


def _content(start_macro):
    return f"""[Desktop Entry]
Type=Application
Name=Natrux
Comment=Macro Bee Swarm Simulator
Exec={_quote(os.path.join(BASE, "lancer.sh"))}{" " + START_ARG if start_macro else ""}
Path={BASE}
Icon={os.path.join(BASE, "ui", "icon.png")}
Terminal=false
X-GNOME-Autostart-Delay=5
"""


def _read():
    try:
        with open(FILE, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def state():
    """(Natrux démarre avec l'ordinateur, la macro aussi)"""
    txt = _read()
    if txt is None or "Hidden=true" in txt:
        return False, False
    return True, any(line.startswith("Exec=") and line.rstrip().endswith(" " + START_ARG)
                     for line in txt.splitlines())


def apply(enabled, start_macro=False):
    """Crée, met à jour ou retire le fichier. OSError si ce n'est pas possible."""
    if not enabled:
        try:
            os.remove(FILE)
        except FileNotFoundError:
            pass
        return
    launcher = os.path.join(BASE, "lancer.sh")
    if not os.access(launcher, os.X_OK):
        os.chmod(launcher, 0o755)
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(FILE, "w", encoding="utf-8") as f:
        f.write(_content(start_macro))


def refresh():
    """Le dossier de Natrux a été déplacé : on corrige le chemin."""
    enabled, start_macro = state()
    if enabled and _read() != _content(start_macro):
        apply(True, start_macro)
