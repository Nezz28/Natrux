"""Commande d'installation d'un paquet selon la distribution, pour les messages d'aide."""
import shutil

# paquet chez Fedora : (Debian / Ubuntu, Arch)
_NAMES = {
    "gamescope": ("gamescope", "gamescope"),
    "git": ("git", "git"),
    "tesseract": ("tesseract-ocr", "tesseract tesseract-data-eng"),
    "python3-xlib": ("python3-xlib", "python-xlib"),
    "python3-gobject": ("python3-gi gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0", "python-gobject"),
    "pipewire-gstreamer": ("gstreamer1.0-pipewire", "gst-plugin-pipewire"),
    "gstreamer1-plugins-base": ("gstreamer1.0-plugins-base", "gst-plugins-base"),
}


def family(path="/etc/os-release"):
    """"dnf", "apt", "pacman", ou "" si la distribution n'est pas reconnue."""
    info = {}
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                key, sep, value = line.strip().partition("=")
                if sep:
                    info[key] = value.strip("\"'")
    except OSError:
        pass
    ids = f"{info.get('ID', '')} {info.get('ID_LIKE', '')}".split()
    for tool, names in (("dnf", ("fedora", "nobara", "rhel")), ("apt", ("debian", "ubuntu")),
                        ("pacman", ("arch",))):
        if any(n in ids for n in names):
            return tool
    return next((t for t, exe in (("dnf", "dnf"), ("apt", "apt-get"), ("pacman", "pacman"))
                 if shutil.which(exe)), "")


def install_hint(package):
    """« sudo apt install tesseract-ocr », ou juste le nom du paquet ailleurs."""
    deb, arch = _NAMES.get(package, (package, package))
    return {"dnf": f"sudo dnf install {package}", "apt": f"sudo apt install {deb}",
            "pacman": f"sudo pacman -S {arch}"}.get(family(), f"install {package}")
