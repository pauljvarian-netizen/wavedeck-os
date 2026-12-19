# WaveDeck OS — Session Handoff Snapshot
* **Repo & Latest Tag:** `pauljvarian-netizen/wavedeck-os` (`v0.3.0`, branch `main`)
* **Station Hardware & OS:** Linux Mint, Yaesu FTdx10 (`/dev/ttyUSB0` @ 38400, `USB AUDIO  CODEC`), SDRplay RSP1B (`2.00 MSPS`, `if_output: false`)
* **Core Services (`scripts/start.sh`):**
  * Hardened pre-flight cleanup (terminates lingering hubs/Nexus/daemons, clears ports `8080`/`8765`/`4532` and serial locks) + clean exit trap.
  * `core/wavedeckd.py` — HTTP UI (`http://127.0.0.1:8080`), WebSocket Event Bus (`ws://127.0.0.1:8765`), Hamlib `rigctld` bridge (`127.0.0.1:4532`).
  * `core/sdr_engine.py` (SoapySDR FFT) & `core/audio_engine.py` (`0–3500 Hz` `AUD0` sub-waterfall).
* **Plugins (`/plugins`):**
  * `cw_decoder.py` — 4 ms (250 Hz) Goertzel envelope + adaptive WPM Morse decoder (`pulse` shared audio).
  * `ft8_decoder.py` — Embedded headless FT8 decoder via `/usr/bin/jt9` (`pulse` shared audio).
  * `psk_rtty_decoder.py` — Native BPSK31 (Squaring AFC + Early-Late timing) & RTTY 45.45/170 (ATC) decoder (`pulse` shared audio).
  * `js8_spots.py` — JS8Call companion bridge (TCP `2442` RX/TX + launch).
  * `qlog_logger.py` — QLog ADIF 3.1.4 UDP bridge (`127.0.0.1:9876`) with click-to-log callsign bar in `ui/index.html`.
* **Testing (`scripts/test_decoders.py`):** Deterministic synthetic signal generator & loopback test for CW, BPSK31, and RTTY (`--noise`, `--offset`).
* **Next Planned Milestones:**
  1. **QoL Auto-Rig Mode & Passband Sync:** Automatically switch transceiver mode (`CW-U` @ `700 Hz` for CW; `DATA-U` for FT8/JS8/PSK31/RTTY) when toggling decoders, with a manual override toggle.
  2. **Unified Click-to-Respond TX Engine:** Mode-aware TX reply strip (CAT `KY` CW keying, BPSK31/RTTY audio modulation + PTT).
  3. Refresh `docs/images/cockpit-preview.png` for the 2-column themeable UI.
