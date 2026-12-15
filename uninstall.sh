#!/usr/bin/env bash
# Removes what install.sh changed on the system (keyboard permissions, app menu shortcut).
# Your Natrux folder and its settings are left untouched.
set -e
echo "== Natrux: uninstall =="
echo "Your sudo password is needed to remove the virtual keyboard permissions."

sudo rm -f /etc/udev/rules.d/99-ruche-macro-uinput.rules /etc/modules-load.d/ruche-macro-uinput.conf
sudo udevadm control --reload-rules
sudo udevadm trigger
rm -f "$HOME/.local/share/applications/ruche-macro.desktop"
rm -f "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/natrux.desktop"      # "Start with the computer"

read -r -p "Also remove $USER from the 'input' group? (other apps may need it) [y/N] " answer
if [ "$answer" = "y" ] || [ "$answer" = "Y" ]; then
    sudo gpasswd -d "$USER" input || true
    echo "Log out and back in for this to take effect."
fi
echo "✔ Done."
