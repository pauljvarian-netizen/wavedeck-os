#!/usr/bin/env bash
# Generates a native Linux .desktop launcher for WaveDeck OS

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(dirname "$SCRIPT_DIR")"
LAUNCHER_SCRIPT="$SCRIPT_DIR/start_wavedeck.sh"

# Use custom icon if present in ui/, otherwise fallback to standard radio/network icon
if [ -f "$APP_DIR/ui/favicon.png" ]; then
    ICON_PATH="$APP_DIR/ui/favicon.png"
else
    ICON_PATH="utilities-terminal"
fi

DESKTOP_CONTENT="[Desktop Entry]
Version=1.0
Type=Application
Name=WaveDeck OS
Comment=Modern Open-Source Amateur Radio Cockpit
Exec=$LAUNCHER_SCRIPT
Path=$APP_DIR
Icon=$ICON_PATH
Terminal=false
Categories=HamRadio;AudioVideo;Network;
StartupNotify=true
"

# Install to Desktop if Desktop folder exists
if [ -d "$HOME/Desktop" ]; then
    echo "$DESKTOP_CONTENT" > "$HOME/Desktop/WaveDeck-OS.desktop"
    chmod +x "$HOME/Desktop/WaveDeck-OS.desktop"
    echo "Created Desktop shortcut: $HOME/Desktop/WaveDeck-OS.desktop"
fi

# Install to Application Menu
mkdir -p "$HOME/.local/share/applications"
echo "$DESKTOP_CONTENT" > "$HOME/.local/share/applications/wavedeck-os.desktop"
chmod +x "$HOME/.local/share/applications/wavedeck-os.desktop"
echo "Installed Application Menu entry: WaveDeck OS"
