#!/usr/bin/env bash
# WaveDeck OS - One-Click Linux Desktop Launcher

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(dirname "$SCRIPT_DIR")"
cd "$APP_DIR" || exit 1

COCKPIT_URL="http://127.0.0.1:8080"
LOG_FILE="$APP_DIR/wavedeck.log"

# If WaveDeck OS is already running, just open the cockpit tab
if pgrep -f "core/wavedeckd.py" > /dev/null; then
    xdg-open "$COCKPIT_URL" >/dev/null 2>&1 &
    exit 0
fi

# Otherwise, run scripts/start.sh silently in the background
# (scripts/start.sh handles pre-flight cleanup, venv-host, daemon, plugins, and opening the browser)
nohup bash "$APP_DIR/scripts/start.sh" "$@" > "$LOG_FILE" 2>&1 &
