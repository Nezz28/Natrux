"""Un seul Natrux ouvert à la fois. Deux fenêtres ouvertes, c'était deux claviers virtuels, des
réglages qui s'écrasent et chaque message Discord (dont le récap) envoyé en double."""
import fcntl
import os
import signal
import time

from . import config as C

_lock = None                                  # gardé ouvert tant que Natrux tourne


def _path():
    return os.path.join(os.environ.get("XDG_RUNTIME_DIR") or C.SETTINGS_DIR, "natrux.lock")


def acquire():
    """True si on est le seul Natrux (ou si le verrou n'est pas possible ici)."""
    global _lock
    if _lock is not None:
        return True
    try:
        os.makedirs(os.path.dirname(_path()), exist_ok=True)
        f = open(_path(), "a+", encoding="utf-8")
    except OSError:
        return True
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        f.close()
        return False
    except OSError:
        f.close()
        return True
    f.seek(0)
    f.truncate()
    f.write(str(os.getpid()))
    f.flush()
    _lock = f
    return True


def _other():
    """Numéro de l'autre Natrux, seulement si c'est bien lui."""
    try:
        with open(_path(), encoding="utf-8") as f:
            pid = int(f.read().strip())
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return pid if b"main.py" in f.read() and pid != os.getpid() else None
    except (OSError, ValueError):
        return None


def close_other(timeout=12):
    """Demande à l'autre Natrux de se fermer (il arrête la macro et le jeu proprement), et de force
    s'il ne répond plus. True si la place est libre."""
    for sig, wait in ((signal.SIGTERM, timeout), (signal.SIGKILL, 3)):
        pid = _other()
        if pid is not None:
            try:
                os.kill(pid, sig)
            except OSError:
                pass
        end = time.time() + wait
        while time.time() < end:
            if acquire():
                return True
            time.sleep(0.2)
    return acquire()
