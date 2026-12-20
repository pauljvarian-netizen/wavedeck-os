#!/usr/bin/env bash
# Optional one-time Linux setup for WaveDeck OS:
# 1. Adds current user to 'dialout' group for USB CAT serial port access
# 2. Configures passwordless restart for sdrplay.service so desktop launchers can reset hung SDRplay drivers

set -e
USER_NAME="${SUDO_USER:-$USER}"

echo "[WaveDeck OS] Adding $USER_NAME to 'dialout' group for CAT serial port access..."
sudo usermod -aG dialout "$USER_NAME"

if systemctl list-unit-files | grep -q "^sdrplay.service"; then
    echo "[WaveDeck OS] Configuring passwordless restart for sdrplay.service..."
    echo "$USER_NAME ALL=(ALL) NOPASSWD: /bin/systemctl restart sdrplay" | sudo tee /etc/sudoers.d/wavedeck-sdrplay > /dev/null
    sudo chmod 0440 /etc/sudoers.d/wavedeck-sdrplay
fi

echo "[WaveDeck OS] Done! Log out and back in once for group changes to take effect."
