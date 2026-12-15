"""Fenêtres « ouvrir / enregistrer » du bureau (kdialog sous KDE, zenity ailleurs) à la place de celle
de Tk, grise et sans raccourcis. Mêmes appels que tkinter.filedialog, qui reste en secours."""
import os
import shutil
import subprocess
import tempfile
import time
import tkinter as tk
from tkinter import filedialog as _tk

_last_dir = None
_open = False


def _start_dir():
    """Dernier dossier utilisé, sinon Téléchargements (c'est là qu'arrivent les fichiers)."""
    if _last_dir and os.path.isdir(_last_dir):
        return _last_dir
    try:
        d = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=3).stdout.strip()
        if os.path.isdir(d):
            return d
    except (OSError, subprocess.TimeoutExpired):
        pass
    return os.path.expanduser("~")


def _commands(kind, title, filetypes, name):
    """Commandes possibles, la mieux adaptée au bureau d'abord."""
    start = os.path.join(_start_dir(), name)
    k = ["kdialog", "--title", title]
    if kind == "many":
        k += ["--multiple", "--separate-output"]
    k += ["--getsavefilename" if kind == "save" else "--getopenfilename", start,
          "\n".join(f"{label} ({pat})" for label, pat in filetypes)]
    z = ["zenity", "--file-selection", f"--title={title}", f"--filename={start}"]
    if kind == "many":
        z += ["--multiple", "--separator=\n"]
    if kind == "save":
        z += ["--save"]
    z += [f"--file-filter={label} | {pat}" for label, pat in filetypes]
    cmds = [k, z] if "kde" in os.environ.get("XDG_CURRENT_DESKTOP", "").lower() else [z, k]
    return [c for c in cmds if shutil.which(c[0])]


def _run(cmd, root):
    """Lance la fenêtre sans figer Natrux. Renvoie les chemins, [] si annulé, None si ça n'a pas marché."""
    with tempfile.TemporaryFile("w+", encoding="utf-8") as out:
        try:
            p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.DEVNULL)
        except OSError:
            return None
        try:
            while p.poll() is None:
                if root is not None:
                    root.update()
                time.sleep(0.02)
        except tk.TclError:                       # Natrux fermé pendant ce temps
            p.terminate()
            return []
        if p.returncode == 1:
            return []
        if p.returncode != 0:
            return None
        out.seek(0)
        return [line for line in out.read().split("\n") if line]


def _ask(kind, parent, title, filetypes, name=""):
    global _last_dir, _open
    if _open:                                     # déjà une fenêtre ouverte
        return []
    _open = True
    try:
        for cmd in _commands(kind, title, filetypes, name):
            paths = _run(cmd, parent)
            if paths is not None:
                break
        else:
            kw = dict(parent=parent, title=title, filetypes=filetypes, initialdir=_start_dir())
            if kind == "save":
                got = _tk.asksaveasfilename(initialfile=name, **kw)
            else:
                got = _tk.askopenfilenames(**kw) if kind == "many" else _tk.askopenfilename(**kw)
            paths = list(got) if isinstance(got, (tuple, list)) else [got] if got else []
        if paths:
            _last_dir = os.path.dirname(paths[0])
        return paths
    finally:
        _open = False


def askopenfilenames(parent=None, title="", filetypes=()):
    return tuple(_ask("many", parent, title, filetypes))


def askopenfilename(parent=None, title="", filetypes=()):
    return (_ask("one", parent, title, filetypes) or [""])[0]


def asksaveasfilename(parent=None, title="", filetypes=(), initialfile="", defaultextension=""):
    path = (_ask("save", parent, title, filetypes, initialfile) or [""])[0]
    if path and defaultextension and not os.path.splitext(path)[1]:
        # la fenêtre n'a pas pu demander « remplacer ? » pour ce nom-là : on n'écrase rien
        base, n = path, 1
        path = base + defaultextension
        while os.path.exists(path):
            n += 1
            path = f"{base}-{n}{defaultextension}"
    return path
