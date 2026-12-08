#!/usr/bin/env bash
# Natrux installer for Fedora / Nobara
set -e
cd "$(dirname "$(readlink -f "$0")")"
DIR="$(pwd)"

echo "== Natrux: installation =="
echo "Your sudo password is needed to install packages and allow the virtual keyboard."

# 1) Python packages
sudo dnf install -y python3 python3-pip python3-tkinter python3-evdev python3-pillow python3-pillow-tk python3-numpy
# Modern UI
python3 -m pip install --user --upgrade customtkinter

# 2) Screenshot tool (for bag detection)
if [ "${XDG_SESSION_TYPE}" = "x11" ]; then
    python3 -m pip install --user mss || echo "(mss not installed: bag detection will use another tool)"
fi
if echo "${XDG_CURRENT_DESKTOP}" | grep -qi kde; then
    sudo dnf install -y spectacle || true
fi

# Wayland: screen sharing through PipeWire (same method as OBS)
sudo dnf install -y python3-gobject gstreamer1-plugins-base pipewire-gstreamer \
    || echo "(PipeWire capture packages not installed: the macro will fall back to Spectacle)"

# Background mode: Roblox in its own virtual screen (gamescope) + keys sent there (python3-xlib)
sudo dnf install -y gamescope python3-xlib \
    || echo "(gamescope / python3-xlib not installed: background mode won't be available)"

# Honey per hour: reads the game's honey counter (OCR)
sudo dnf install -y tesseract || echo "(tesseract not installed: honey per hour won't be shown)"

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
Icon=$DIR/assets/icon.png
StartupWMClass=Natrux
Terminal=false
Categories=Game;
EOF

echo
echo "✔ Installation complete."
echo "➜ Log out and back in (or reboot) once so the 'input' group takes effect."
echo "➜ Then start \"Natrux\" from the app menu, or run ./lancer.sh"
