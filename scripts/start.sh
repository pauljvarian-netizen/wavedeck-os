#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

RIG_PROFILE="${1:-rigs/ftdx10.yaml}"
EXTRA_ARGS="${*:2}"
HTTP_PID=""

cleanup() {
  echo ""
  echo "[WaveDeck OS] Shutting down cockpit services..."
  if [[ -n "$HTTP_PID" ]] && kill -0 "$HTTP_PID" 2>/dev/null; then
    kill "$HTTP_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

# 1. Select virtual environment (prefer venv-host for live hardware)
if [[ -f "venv-host/bin/activate" ]]; then
  source "venv-host/bin/activate"
elif [[ -f ".venv/bin/activate" ]]; then
  source ".venv/bin/activate"
else
  echo "[WaveDeck OS] Error: No virtual environment found (venv-host or .venv)."
  exit 1
fi

# 2. Reset SDRplay API service in live mode (skip if --sim is passed)
if [[ "$*" != *"--sim"* ]] && command -v systemctl >/dev/null 2>&1; then
  if systemctl list-unit-files | grep -q "^sdrplay.service"; then
    echo "[WaveDeck OS] Refreshing SDRplay API service..."
    sudo -n systemctl restart sdrplay 2>/dev/null || sudo systemctl restart sdrplay || true
  fi
fi

# 3. Free port 8080 safely and start UI server explicitly on 127.0.0.1
if command -v fuser >/dev/null 2>&1; then
  fuser -k 8080/tcp >/dev/null 2>&1 || true
fi
python3 -m http.server 8080 --bind 127.0.0.1 --directory ui >/dev/null 2>&1 &
HTTP_PID=$!

echo "===================================================="
echo " WaveDeck OS Running"
echo " Cockpit UI : http://127.0.0.1:8080"
echo " Event Bus  : ws://127.0.0.1:8765"
echo " Press Ctrl+C once to stop all services cleanly."
echo "===================================================="

# 4. Wait until port 8080 is ready, then open browser
if [[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]]; then
  (
    for _ in {1..20}; do
      if curl -s http://127.0.0.1:8080 >/dev/null 2>&1; then
        xdg-open "http://127.0.0.1:8080" >/dev/null 2>&1 || true
        break
      fi
      sleep 0.2
    done
  ) &
fi

# 5. Run core daemon in foreground
python3 core/wavedeckd.py --rig "$RIG_PROFILE" $EXTRA_ARGS
