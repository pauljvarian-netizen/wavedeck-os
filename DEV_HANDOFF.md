# WaveDeck OS — Session Handoff Snapshot
* **Repo & Latest Tag:** `pauljvarian-netizen/wavedeck-os` (`v0.6.0-beta`, branch `main`)
* **Station Hardware & OS:** Linux Mint, Yaesu FTdx10 (`/dev/ttyUSB0` @ 38400, `USB AUDIO  CODEC`), SDRplay RSP1B (`2.00 MSPS`, `if_output: false`)
* **Architectural Design Principle (3-Tier Mode Strategy):**
  1. **Tier 1 — Native Python/DSP Engines (Primary):** Zero legacy GUIs (`cw_decoder.py`, `ft8_decoder.py` [FT8/FT4/WSPR], `psk_rtty_decoder.py` [PSK31/RTTY], `tx_engine.py` [universal FT8 8-GFSK + Auto-Seq, CW, BPSK31, RTTY, JS8 TX]).
  2. **Tier 2 — Headless / Hidden Background Bridges:** Zero legacy windows shown (`qlog_logger.py` UDP `9876`, `js8_spots.py` TCP `2442`, future `fldigi_bridge.py` XML-RPC `7362` for Olivia/Contestia/Thor).
  3. **Tier 3 — External Companion Apps:** Connect strictly via WaveDeck's Hamlib `rigctld` TCP bridge (`127.0.0.1:4532`) (e.g., `Pat` + `VARA HF` Winlink).
* **Completed Capabilities (`v0.6.0-beta`):**
  * **Full Two-Way Automated FT8 Station (`plugins/tx_engine.py` + `plugins/ft8_decoder.py` + `ui/index.html`):** Verified on live RF (`AB5KM` QSO completed). Features 79-tone 8-GFSK synthesis (`/usr/bin/ft8code`), 15s UTC slot scheduling with 5-cycle Auto-CQ, WSJT-X dual-pane `Band Activity` + `Replies to My Call` console, Electric Cyan operator callsign badges, 4-step `Auto-Seq` (`CQ` -> `Report` -> `RR73` -> `Auto-Log to QLog`), and `Drive` ALC control.
  * **Multi-Bar TX/RX Telemetry:** Dedicated `S-Meter (RX)`, `PO` (calibrated Watts), `ALC`, and `SWR` horizontal meters.
  * **Unified Cross-Rig TX & RX Suite:** Shaped-audio CW (`700 Hz`), raised-cosine BPSK31, 45.45/170 RTTY, FT4, WSPR, JS8Call, mutually exclusive mode toggles, Auto-Rig Mode + Auto-DNR Off + band-aware Auto-QSY, per-digit VFO wheel/click tuning, and `scripts/test_decoders.py`.
* **Next Planned Milestones:**
  1. **Capture & Replace `docs/images/cockpit-preview.png`:** Screenshot the new `v0.6.0-beta` dual-pane Steampunk Brass / Modern Slate cockpit for the GitHub README.
  2. **Tier 2 Headless Bridges:** Auto-minimize JS8Call on launch + optional headless `fldigi` XML-RPC bridge (`7362`) for Olivia/Contestia.
