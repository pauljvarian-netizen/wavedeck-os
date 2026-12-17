# WaveDeck OS — Core Architecture Specification

## 1. Strict Separation of Concerns
1. **The Core Daemon (`core/wavedeckd.py`)** has zero UI dependencies. It owns hardware I/O (CAT serial ports, SDR IQ streams, USB audio devices) and broadcasts normalized JSON/binary state over a local WebSocket bus (`ws://127.0.0.1:8765`).
2. **Hardware Profiles (`rigs/*.yaml`)** define how to parse and format commands for a specific radio or SDR without hardcoding manufacturer logic in Python.
3. **The UI (`ui/`)** is a pure client of the WebSocket bus. Any interface—desktop browser, tablet, or custom faceplate—renders state received from the bus and sends standard intent commands (`SET_FREQ`, `SET_MODE`, `PTT`).
4. **Simulation Mode (`--sim`)** is a first-class requirement so contributors can develop UI widgets and plugins without physical radio hardware attached.

## 2. Normalized Event Bus Schema (Draft)
* `rig.state` -> `{ "freq_hz": 14074000, "mode": "USB", "s_meter": -73, "tx": false }`
* `spectrum.frame` -> Binary Float32 FFT array + center frequency + sample rate
* `modem.decode` -> `{ "protocol": "FT8", "snr": -12, "text": "CQ DX ..." }`
