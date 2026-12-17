#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

pkill -f "core/wavedeckd.py" 2>/dev/null || true
pkill -f "plugins/cw_decoder.py" 2>/dev/null || true
pkill -f "plugins/ft8_decoder.py" 2>/dev/null || true
pkill -f "plugins/js8_spots.py" 2>/dev/null || true
sleep 0.3

RIG_PROFILE="${1:-rigs/ftdx10.yaml}"
EXTRA_ARGS="${*:2}"
PIDS=()

cleanup() {
  echo ""
  echo "[WaveDeck OS] Stopping daemon and plugins..."
  for pid in "${PIDS[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT INT TERM

if [[ -f "venv-host/bin/activate" ]]; then
  source "venv-host/bin/activate"
elif [[ -f ".venv/bin/activate" ]]; then
  source ".venv/bin/activate"
fi

if [[ "$*" != *"--sim"* ]] && command -v systemctl >/dev/null 2>&1; then
  if systemctl list-unit-files | grep -q "^sdrplay.service"; then
    sudo -n systemctl restart sdrplay 2>/dev/null || sudo systemctl restart sdrplay || true
  fi
fi

python3 core/wavedeckd.py --rig "$RIG_PROFILE" $EXTRA_ARGS &
PIDS+=($!)
sleep 2.2

python3 plugins/cw_decoder.py &
PIDS+=($!)

python3 plugins/ft8_decoder.py $EXTRA_ARGS &
PIDS+=($!)

python3 plugins/js8_spots.py &
PIDS+=($!)

if [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]]; then
  (sleep 0.5 && xdg-open "http://127.0.0.1:8080" >/dev/null 2>&1) &
fi

wait "${PIDS[0]}"
