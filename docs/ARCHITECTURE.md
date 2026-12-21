# WaveDeck OS — Core Architecture Specification (`Schema v1.0`)

## 1. Strict Separation of Concerns
1. **The Core Daemon (`core/wavedeckd.py`)** has zero UI dependencies. It owns hardware I/O via dedicated worker modules (`core/sdr_engine.py` for wideband IQ, `core/audio_engine.py` for `0–3500 Hz` USB audio FFTs, and `core/rigctl_bridge.py` for Hamlib `rigctld` TCP compatibility on `127.0.0.1:4532`) and broadcasts normalized JSON/binary state over a local WebSocket bus (`ws://127.0.0.1:8765`).
2. **Hardware Profiles (`rigs/*.yaml`)** define how to parse and format both ASCII CAT (`;`-terminated) and native binary CI-V hex (`FD`-terminated) commands for Yaesu, Kenwood, Icom, and Xiegu transceivers without hardcoding manufacturer logic in Python.
3. **Decoders & Companion Bridges (`plugins/`):** Modular WebSocket clients (`cw_decoder.py`, `ft8_decoder.py`, `js8_spots.py`, `psk_rtty_decoder.py`, `qlog_logger.py`, `tx_engine.py`) subscribe to audio/rig events and publish decoded text and RF spots back onto the event bus without coupling DSP code to the core daemon.
4. **The UI (`ui/`)** is a pure client of the WebSocket bus. Any interface—desktop browser, tablet, or custom faceplate (`ui/custom.html`)—renders state received from the bus and sends standard intent commands.
5. **External Hardware Bridges (Future / Out-of-Core):** Vintage or analog transceivers without native CAT/USB interfaces remain strictly outside the core daemon and integrate as standard WebSocket clients speaking this v1.0 bus contract.
6. **Simulation Mode (`--sim`)** is a first-class requirement so contributors can develop UI widgets and plugins without physical radio hardware attached.

---

## 2. Hardware Safety & Reliability Rules
* **PTT Disconnect, Heartbeat & TOT Watchdogs:**
  * **Disconnect Watchdog:** If the active WebSocket control client (`tx_owner`) disconnects or the client count drops to zero while `tx: true`, `wavedeckd` immediately sends the rig's unkey command (`tx_off`) and clears `sdr.tx_muted`.
  * **TX Heartbeat Watchdog (`3.0s`):** Clients keying PTT with `"heartbeat": true` (used by the browser UI) must send `PING` keepalives at least every `3.0s`; if a remote connection stalls silently, `wavedeckd` forces PTT off and broadcasts `rig.watchdog`.
  * **Global TOT Ceiling (`180s`):** Any continuous transmission exceeding `180s` is automatically unkeyed regardless of client type.
* **SDR Front-End Protection Metadata:** Every rig YAML profile must declare `if_output: true|false`. When `if_output: false` (e.g., FTdx10, FT-710) and an SDR is active, `wavedeckd` blanks the SDR stream during TX (`tx_muted`) and broadcasts `rig.tx_pre` prior to keying so external T/R relays or UI safety banners engage immediately.

---

## 3. Interoperability & Diagnostics
* **Zero-Config Logger & Modem Bridge (`core/rigctl_bridge.py`):** Exposes a `rigctld`-compatible TCP server (`127.0.0.1:4532`) so external logbooks and companion apps (QLog, JS8Call, WSJT-X) track VFO, mode, and CAT PTT without virtual serial port splitters.
* **Wideband Skimmer UDP Feed (`127.0.0.1:7373`):** `plugins/wideband_skimmer.py` analyzes the `2.00 MHz` RF spectrum stream, publishes click-to-QSY `spot.rf` activity markers across CW/DIGI/SSB sub-bands, and broadcasts JSON `skimmer.scan` peak snapshots over localhost UDP port `7373`.
* **Diagnostic CAT Trace Recorder:** Built-in capability to inspect raw TX/RX serial frames so contributors can validate new manufacturer YAML profiles.

---

## 4. Frozen WebSocket Event Bus Schema (`v1.0` @ `ws://127.0.0.1:8765`)

### 4.1 Outbound JSON Envelope (Daemon -> Clients)
All JSON messages broadcast by `wavedeckd` follow the versioned envelope:
```json
{
  "v": 1,
  "event": "<event_name>",
  "data": { ... }
}
```

#### Core System & Rig Events
* **`bus.hello`** *(Sent immediately upon WebSocket connection)*:
  ```json
  { "schema_version": "1.0", "app": "WaveDeck OS", "sdr_active": true, "audio_active": true }
  ```
* **`rig.state`** *(Broadcast at ~6.6 Hz / 150 ms poll interval and on state change)*:
  ```json
  {
    "freq_hz": 14074000,
    "mode": "DATA-U",
    "s_meter": -73,
    "power_watts": 0.0,
    "swr": 1.0,
    "alc": 0.0,
    "tx": false,
    "if_output": false,
    "usb_audio": "READY",
    "audio_rx_db": -42.5
  }
  ```
  *(Note: `power_watts`, `swr`, and `alc` are standardized v1.0 telemetry keys for TX metering widgets; profiles that do not yet poll TX meters may omit them or report `0.0`.)*
* **`rig.tx_pre`** *(Emitted immediately before keying PTT)*:
  ```json
  { "if_output": false }
  ```
* **`PONG`** *(Direct reply to client `PING`)*:
  ```json
  { "event": "PONG", "ts": 1700000000.0 }
  ```

#### Plugin & Bridge Events (Relayed via `PUBLISH`)
* **`spot.rf`**: `{ "call": "W1AW", "freq_hz": 14075500, "snr": -6, "text": "CQ W1AW EM64", "ts": 1700000000.0 }`
* **`modem.decode`**: `{ "protocol": "FT8|FT4|WSPR|CW|PSK31|RTTY|JS8", "text": "[+02 dB | 1450 Hz] CQ ..." }`
* **`js8.status` / `js8.launch` / `js8.tx`**: Companion bridge state and outbound message frames.

---

### 4.2 Inbound JSON Commands (Clients -> Daemon)
Clients (UIs, plugins, external bridges) send flat JSON objects with a required `"cmd"` key:

* **`SET_FREQ`**: `{ "cmd": "SET_FREQ", "freq_hz": 14074000 }`
* **`SET_MODE`**: `{ "cmd": "SET_MODE", "mode": "USB" }`
* **`SET_SDR_GAIN`**: `{ "cmd": "SET_SDR_GAIN", "gain_db": 38.0 }` *(Updates SDR RF gain and persists per amateur band)*
* **`PTT`**: `{ "cmd": "PTT", "tx": true, "heartbeat": true }` *(Assigns `tx_owner`; optional `heartbeat: true` enforces `3.0s` `PING` keepalive during TX)*
* **`RIG_ACTION`**: `{ "cmd": "RIG_ACTION", "action": "<yaml_write_key>", ...params }` *(Executes a named CAT command defined in `rigs/*.yaml`)*
* **`PUBLISH`**: `{ "cmd": "PUBLISH", "event": "spot.rf", "data": { ... } }` *(Allows plugins to broadcast normalized events to all connected UIs and loggers)*
* **`GET_SETUP` / `SAVE_SETUP`**: `{ "cmd": "GET_SETUP" }` / `{ "cmd": "SAVE_SETUP", "config": { ... } }` *(Reads/writes `config/station.json` and scans live serial ports & YAML rig profiles)*
* **`AUDIO_STREAM`**: `{ "cmd": "AUDIO_STREAM", "enabled": true }` *(Optional per-client opt-in for `16 kHz` WebAudio RX/TX voice streaming; zero overhead when off)*
* **`PING`**: `{ "cmd": "PING" }` *(Keepalive check; returns `PONG`)*
* **`UI_HELLO`**: `{ "cmd": "UI_HELLO" }` *(Registers browser UI client; triggers 60s auto-release if all UI tabs close)*
* **`SHUTDOWN`**: `{ "cmd": "SHUTDOWN" }` *(Safely unkeys PTT, stops daemon/plugins, and releases hardware ports)*

---

### 4.3 Outbound Binary Frames (High-Rate Waterfall Streams)
* **RF Spectrum Frame (~30 FPS):** `Float64 center_hz` + `Uint32 sample_rate` + `Float32[] dbfs_bins`
* **Audio Sub-Waterfall Frame (~15 FPS):** `Uint32 magic (0x41554430 / "AUD0")` + `Float32 max_hz` + `Float32[] dbfs_bins`
* **On-Demand Remote RX Audio (`PCM0`):** `Uint32 magic (0x50434D30)` + `Uint32 sample_rate (16000)` + `Int16[] mono_pcm` *(Sent only to clients opted in via `AUDIO_STREAM`)*
* **On-Demand Remote TX Mic Audio (`TXA0`):** `Uint32 magic (0x54584130)` + `Uint32 sample_rate (16000)` + `Int16[] mono_pcm` *(Inbound from `tx_owner` during active `PTT`)*
