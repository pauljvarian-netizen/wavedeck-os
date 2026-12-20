#!/usr/bin/env bash
# WaveDeck OS - Clean Stop Script

pkill -f "core/wavedeckd.py" 2>/dev/null || true
pkill -f "core/rigctl_bridge.py" 2>/dev/null || true
pkill -f "plugins/.*\.py" 2>/dev/null || true

if command -v notify-send >/dev/null 2>&1; then
    notify-send "WaveDeck OS" "Daemon and plugins stopped."
fi
