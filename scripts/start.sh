#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "[WaveDeck OS] Running pre-flight cleanup..."

# 1. Stop any lingering WaveDeck OS core processes or plugins
pkill -f "core/wavedeckd.py" 2>/dev/null || true
pkill -f "core/rigctl_bridge.py" 2>/dev/null || true
pkill -f "plugins/.*\.py" 2>/dev/null || true

# 2. Stop older FTDX10 Station Control, Nexus, and standalone rig daemons
pkill -f "radio_hub.py" 2>/dev/null || true
pkill -f "gui_hub.py" 2>/dev/null || true
pkill -f "ftdx10.*station" 2>/dev/null || true
pkill -fi "nexus" 2>/dev/null || true
pkill -x "rigctld" 2>/dev/null || true
pkill -x "flrig" 2>/dev/null || true

# 3. Release WaveDeck OS & Hamlib TCP ports (8080 HTTP, 8765 WS, 4532 rigctld)
if command -v fuser >/dev/null 2>&1; then
  for PORT in 8080 8765 4532; do
    if fuser "${PORT}/tcp" >/dev/null 2>&1; then
      echo "[WaveDeck OS] Releasing TCP port ${PORT}..."
      fuser -k "${PORT}/tcp" >/dev/null 2>&1 || true
    fi
  done

  # 4. Release any process still holding the FTdx10 CAT serial port (skip in --sim mode)
  if [[ "$*" != *"--sim"* ]]; then
    for DEV in /dev/ttyUSB0 /dev/ftdx10_cat; do
      if [[ -e "$DEV" ]] && fuser "$DEV" >/dev/null 2>&1; then
        echo "[WaveDeck OS] Releasing serial device ${DEV}..."
        fuser -k "$DEV" >/dev/null 2>&1 || true
      fi
    done
  fi
fi

sleep 0.5

if [[ $# -gt 0 && "$1" != -* ]]; then
  RIG_PROFILE="$1"
  shift
else
  RIG_PROFILE="rigs/ftdx10.yaml"
fi
EXTRA_ARGS="$*"
PIDS=()

cleanup() {
  echo ""
  echo "[WaveDeck OS] Stopping daemon and plugins..."
  for pid in "${PIDS[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
  pkill -f "plugins/.*\.py" 2>/dev/null || true
  echo "[WaveDeck OS] Clean shutdown complete."
}
trap cleanup EXIT INT TERM

if [[ -f "venv-host/bin/activate" ]]; then
  source "venv-host/bin/activate"
elif [[ -f ".venv/bin/activate" ]]; then
  source ".venv/bin/activate"
fi

if [[ "$*" != *"--sim"* ]] && command -v systemctl >/dev/null 2>&1; then
  if systemctl list-unit-files | grep -q "^sdrplay.service"; then
    if sudo -n systemctl restart sdrplay 2>/dev/null; then
      echo "[WaveDeck OS] SDRplay service refreshed."
    elif [[ -t 0 ]]; then
      echo "[WaveDeck OS] Refreshing SDRplay USB driver service (enter sudo password, or Ctrl+C to skip)..."
      sudo systemctl restart sdrplay 2>/dev/null || true
    else
      echo "[WaveDeck OS] Skipping SDRplay service restart (run scripts/setup_linux_permissions.sh to enable automatic refresh)."
    fi
  fi
fi

python3 core/wavedeckd.py --rig "$RIG_PROFILE" $EXTRA_ARGS &
PIDS+=($!)
sleep 2.2

python3 plugins/cw_decoder.py &
PIDS+=($!)

python3 plugins/ft8_decoder.py &
PIDS+=($!)

python3 plugins/js8_spots.py &
PIDS+=($!)

# Uncomment once Milestone 1 is added:
python3 plugins/qlog_logger.py &
PIDS+=($!)

python3 plugins/psk_rtty_decoder.py &
PIDS+=($!)

python3 plugins/tx_engine.py &
PIDS+=($!)

python3 plugins/wideband_skimmer.py &
PIDS+=($!)

python3 plugins/pota_sota_spots.py &
PIDS+=($!)

if [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]]; then
  (sleep 0.5 && xdg-open "http://127.0.0.1:8080" >/dev/null 2>&1) &
fi

wait "${PIDS[0]}"
