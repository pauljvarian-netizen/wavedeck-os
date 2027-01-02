#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

echo "=================================================="
echo "  WaveDeck OS - Linux One-Click Setup & Launcher"
echo "=================================================="

if ! python3 -m venv --help >/dev/null 2>&1; then
  echo "[1/4] Installing python3-venv and audio dependencies..."
  sudo apt-get update && sudo apt-get install -y python3-venv python3-pip libportaudio2
fi

if ! id -nG "$USER" | grep -qw "dialout"; then
  echo "[2/4] Granting USB serial port permission (dialout group)..."
  sudo usermod -aG dialout "$USER" || true
fi

if [[ ! -d "venv-host" ]]; then
  echo "[3/4] Creating Python virtual environment (venv-host)..."
  python3 -m venv --system-site-packages venv-host
fi

source venv-host/bin/activate
pip install --quiet --upgrade pip
pip install --quiet -r requirements.txt

if [[ -f "launchers/install_linux_desktop.sh" ]]; then
  echo "[4/4] Creating Desktop & Application Menu shortcuts..."
  bash launchers/install_linux_desktop.sh || true
fi

echo "Setup complete! Starting WaveDeck OS..."
chmod +x launchers/*.sh scripts/*.sh 2>/dev/null || true
exec bash launchers/start_wavedeck.sh
