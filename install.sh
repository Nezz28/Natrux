#!/usr/bin/env bash
# Natrux installer: Fedora / Nobara, Debian / Ubuntu / Linux Mint, Arch / Manjaro
set -e
cd "$(dirname "$(readlink -f "$0")")"
DIR="$(pwd)"

if [ ! -f "$DIR/main.py" ]; then
    echo "Put this file in the Natrux folder (next to main.py), then run it again."
    exit 1
fi

echo "== Natrux: installation =="

# --- which distribution?
ID="" ID_LIKE="" PRETTY_NAME="this system"
[ -r /etc/os-release ] && . /etc/os-release
case " $ID $ID_LIKE " in
    *" fedora "*|*" nobara "*|*" rhel "*) PM=dnf ;;
    *" debian "*|*" ubuntu "*) PM=apt ;;
    *" arch "*) PM=pacman ;;
    *) PM="" ;;
esac
if [ -z "$PM" ] || [ -e /run/ostree-booted ] || ! command -v "${PM/#apt/apt-get}" >/dev/null; then
    echo "The installer doesn't know $PRETTY_NAME. It works on Fedora, Debian, Ubuntu, Arch and their variants."
    echo "Elsewhere, install these yourself: Python 3 with tkinter, evdev, Pillow (with ImageTk), numpy,"
    echo "PyGObject and python-xlib, the GStreamer PipeWire plugin, gamescope, tesseract, and customtkinter (pip)."
    exit 1
fi
echo "System: $PRETTY_NAME"

# --- sudo (a Debian installed with a root password doesn't give it to your user)
echo "Your sudo password is needed to install packages and allow the virtual keyboard."
if ! command -v sudo >/dev/null || ! sudo -v; then
    echo
    echo "Your user can't use sudo. As root, once:"
    echo "    su -"
    echo "    apt install sudo && usermod -aG sudo $USER     (Debian / Ubuntu; group 'wheel' elsewhere)"
    echo "Then restart the computer and run this installer again."
    exit 1
fi

case $PM in
dnf)
    BASE="python3 python3-pip python3-tkinter python3-evdev python3-pillow python3-pillow-tk python3-numpy"
    CAPTURE="python3-gobject gstreamer1-plugins-base pipewire-gstreamer"
    XLIB="python3-xlib"; OCR="tesseract"; SPECTACLE="spectacle"
    install_pkgs() { sudo dnf install -y "$@"; } ;;
apt)
    BASE="python3 python3-pip python3-tk python3-evdev python3-pil python3-pil.imagetk python3-numpy"
    CAPTURE="python3-gi gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0 gstreamer1.0-plugins-base gstreamer1.0-pipewire"
    XLIB="python3-xlib"; OCR="tesseract-ocr"; SPECTACLE="kde-spectacle"
    install_pkgs() { sudo apt-get install -y "$@"; }
    sudo apt-get update || echo "(package list not refreshed)" ;;
pacman)
    BASE="python python-pip tk python-evdev python-pillow python-numpy"
    CAPTURE="python-gobject gst-plugins-base gst-plugin-pipewire"
    XLIB="python-xlib"; OCR="tesseract tesseract-data-eng"; SPECTACLE="spectacle"
    install_pkgs() { sudo pacman -S --needed --noconfirm "$@"; } ;;
esac

# 1) Python packages (the lists above are split into words on purpose)
install_pkgs $BASE
# Modern UI. Only for your user: Debian, Ubuntu and Arch refuse pip without this variable
export PIP_BREAK_SYSTEM_PACKAGES=1
python3 -m pip install --user --upgrade customtkinter

# 2) Screenshot tool (for bag detection)
if [ "${XDG_SESSION_TYPE}" = "x11" ]; then
    python3 -m pip install --user mss || echo "(mss not installed: bag detection will use another tool)"
fi
if echo "${XDG_CURRENT_DESKTOP}" | grep -qi kde; then
    install_pkgs $SPECTACLE || true
fi

# Wayland: screen sharing through PipeWire (same method as OBS)
install_pkgs $CAPTURE \
    || echo "(PipeWire capture packages not installed: the macro will fall back to Spectacle)"

# Background mode: Roblox in its own virtual screen (gamescope) + keys sent there (python3-xlib)
install_pkgs $XLIB || echo "(python3-xlib not installed: background mode won't be available)"
GAMESCOPE=yes
if ! command -v gamescope >/dev/null && ! install_pkgs gamescope; then
    GAMESCOPE=no
elif ! gamescope --help 2>&1 | grep -q -- --backend; then
    GAMESCOPE=no                                # Debian 12: too old to run without a window
fi

# Quest names and a few numbers (OCR)
install_pkgs $OCR || echo "(tesseract not installed: some quest names won't be read)"

# 3) Virtual keyboard: uinput module + permissions for the 'input' group
echo uinput | sudo tee /etc/modules-load.d/ruche-macro-uinput.conf >/dev/null
sudo modprobe uinput
echo 'KERNEL=="uinput", SUBSYSTEM=="misc", GROUP="input", MODE="0660", OPTIONS+="static_node=uinput"' \
    | sudo tee /etc/udev/rules.d/99-ruche-macro-uinput.rules >/dev/null
sudo udevadm control --reload-rules
sudo udevadm trigger
sudo chgrp input /dev/uinput && sudo chmod 0660 /dev/uinput || true

# 4) Your user in the 'input' group (reading F1/F2/F3 and recording)
sudo usermod -aG input "$USER"

# 5) App menu shortcut
chmod +x "$DIR/lancer.sh"
mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/ruche-macro.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Natrux
Comment=Macro Bee Swarm Simulator
Exec=$DIR/lancer.sh
Path=$DIR
Icon=$DIR/ui/icon.png
StartupWMClass=Natrux
Terminal=false
Categories=Game;
EOF

echo
echo "✔ Installation complete."
if [ "$GAMESCOPE" = no ]; then
    echo "• $PRETTY_NAME has no gamescope package, or one that is too old: no background mode. Natrux plays in the normal"
    echo "  Roblox window instead, so leave that window in front while the macro runs."
fi
if ! command -v flatpak >/dev/null || ! flatpak info org.vinegarhq.Sober >/dev/null 2>&1; then
    echo "• Sober (Roblox) isn't installed yet: https://sober.vinegarhq.org"
fi
echo "➜ Log out and back in (or reboot) once so the 'input' group takes effect."
echo "➜ Then start \"Natrux\" from the app menu, or run ./lancer.sh"
