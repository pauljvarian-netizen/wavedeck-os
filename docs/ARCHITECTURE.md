# WaveDeck OS — Core Architecture Specification

## 1. Strict Separation of Concerns
1. **The Core Daemon (`core/wavedeckd.py`)** has zero UI dependencies. It owns hardware I/O via dedicated worker modules (`core/sdr_engine.py` for wideband IQ, `core/audio_engine.py` for `0–3500 Hz` USB audio FFTs, and `core/rigctl_bridge.py` for Hamlib `rigctld` TCP compatibility on `127.0.0.1:4532`) and broadcasts normalized JSON/binary state over a local WebSocket bus (`ws://127.0.0.1:8765`).
2. **Hardware Profiles (`rigs/*.yaml`)** define how to parse and format both ASCII CAT (`;`-terminated) and native binary CI-V hex (`FD`-terminated) commands for Yaesu, Kenwood, Icom, and Xiegu transceivers without hardcoding manufacturer logic in Python.
3. **Decoders & Companion Bridges (`plugins/`):** Modular WebSocket clients (`cw_decoder.py`, `ft8_decoder.py`, `js8_spots.py`) subscribe to audio/rig events and publish decoded text and RF spots back onto the event bus without coupling DSP code to the core daemon.
4. **The UI (`ui/`)** is a pure client of the WebSocket bus. Any interface—desktop browser, tablet, or custom faceplate—renders state received from the bus and sends standard intent commands (`SET_FREQ`, `SET_MODE`, `PTT`, `RIG_ACTION`).
5. **Simulation Mode (`--sim`)** is a first-class requirement so contributors can develop UI widgets and plugins without physical radio hardware attached.

## 2. Hardware Safety & Reliability Rules
* **PTT Disconnect Watchdog:** If the active WebSocket control client drops or loses heartbeat while `tx: true`, `wavedeckd` immediately sends the rig's unkey command (`tx_off`) to prevent stuck transmitters.
* **SDR Front-End Protection Metadata:** Every rig YAML profile must declare `if_output: true|false`. When `if_output: false` (e.g., FTdx10, FT-710) and an SDR is active, the UI displays an RF safety warning, blanks the SDR stream during TX (`tx_muted`), and emits a `rig.tx_pre` event so T/R relays can trigger before RF is keyed.

## 3. Interoperability & Diagnostics
* **Zero-Config Logger & Modem Bridge (`core/rigctl_bridge.py`):** Exposes a `rigctld`-compatible TCP server (`127.0.0.1:4532`) so external logbooks and companion apps (QLog, JS8Call, WSJT-X) track VFO, mode, and CAT PTT without virtual serial port splitters.
* **Diagnostic CAT Trace Recorder:** Built-in capability to inspect raw TX/RX serial frames so contributors can validate new manufacturer YAML profiles.

## 4. Normalized Event Bus Schema (`ws://127.0.0.1:8765`)
* **RF Spectrum Frame (Binary):** `Float64 center_hz` + `Uint32 sample_rate` + `Float32[] dbfs_bins`
* **Audio Sub-Waterfall Frame (Binary):** `Uint32 magic (0x41554430 / "AUD0")` + `Float32 max_hz` + `Float32[] dbfs_bins`
* **`rig.state` (JSON):** `{ "freq_hz": 14074000, "mode": "DATA-U", "s_meter": -73, "tx": false, "usb_audio": "READY" }`
* **`spot.rf` (JSON):** `{ "call": "W1AW", "freq_hz": 14075500, "snr": -6, "text": "CQ W1AW EM64", "ts": 1700000000.0 }`
* **`modem.decode` (JSON):** `{ "protocol": "FT8|CW|JS8", "text": "[+02 dB | 1450 Hz] CQ ..." }`
* **JS8Call Bridge Events (JSON):** `js8.status` (`connected`, `available`), `js8.launch`, and `js8.tx` (`text`)
