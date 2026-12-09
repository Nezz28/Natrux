#!/usr/bin/env bash
# Rewrites the "Natrux" app-menu shortcut (name, logo). No sudo needed.
cd "$(dirname "$(readlink -f "$0")")"
DIR="$(pwd)"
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
# refresh the KDE app menu
command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 >/dev/null 2>&1
command -v update-desktop-database >/dev/null && update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1
echo "✔ App menu shortcut updated."

#bite