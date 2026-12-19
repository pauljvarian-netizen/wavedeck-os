# WaveDeck OS — Session Handoff Snapshot
* **Repo & Latest Tag:** `pauljvarian-netizen/wavedeck-os` (`v0.4.0`, branch `main`)
* **Station Hardware & OS:** Linux Mint, Yaesu FTdx10 (`/dev/ttyUSB0` @ 38400, `USB AUDIO  CODEC`), SDRplay RSP1B (`2.00 MSPS`, `if_output: false`)
* **Architectural Design Principle (3-Tier Mode Strategy):**
  1. **Tier 1 — Native Python/DSP Engines (Primary):** Zero legacy GUIs (`cw_decoder.py`, `ft8_decoder.py` [FT8/FT4/WSPR], `psk_rtty_decoder.py` [PSK31/RTTY], `tx_engine.py` [universal CW/BPSK31/RTTY/JS8 TX]).
  2. **Tier 2 — Headless / Hidden Background Bridges:** Zero legacy windows shown (`qlog_logger.py` UDP `9876`, `js8_spots.py` TCP `2442`, future `fldigi_bridge.py` XML-RPC `7362` for Olivia/Contestia/Thor).
  3. **Tier 3 — External Companion Apps:** Connect strictly via WaveDeck's Hamlib `rigctld` TCP bridge (`127.0.0.1:4532`) (e.g., `Pat` + `VARA HF` Winlink).
* **Completed Capabilities (`v0.4.0`):**
  * **Unified Click-to-Respond TX (`plugins/tx_engine.py` + `ui/index.html`):** Cross-rig PTT + shaped-audio CW (`700 Hz`), raised-cosine BPSK31, 45.45/170 RTTY, and JS8Call TX strip (`CQ`, `Reply`, `599`, `73` macros + `Abort` failsafe + instant `modem.tx_state` RX muting).
  * **Full Tier-1 Native RX Suite:** 4 ms Goertzel CW (`cw_decoder.py`), headless `jt9`/`wsprd` FT8/FT4/WSPR (`ft8_decoder.py`), Squaring-AFC + Early-Late BPSK31 & ATC RTTY (`psk_rtty_decoder.py`).
  * **Cockpit QoL & Logging:** Mutually exclusive mode buttons synced to rig mode on startup, Auto-Rig Mode + Auto-DNR Off + band-aware Auto-QSY, per-digit VFO scroll/click tuning, Audio Waterfall `Floor`/`Contrast`/`TX=RX: LOCKED`, and click-to-log QLog ADIF 3.1.4 UDP (`9876`).
  * **Synthetic Test Suite (`scripts/test_decoders.py`):** Offline DSP loopback verification (`--noise`, `--offset`).
* **Next Planned Milestones:**
  1. **Native FT8 / FT4 TX (`ft8code` / `ft4code` + 15s/7.5s UTC Cycle Scheduler):** Complete two-way FT8/FT4 QSOs natively inside WaveDeck OS.
  2. **Tier 2 Headless Bridges:** Auto-minimize JS8Call on launch + optional headless `fldigi` XML-RPC bridge (`7362`) for Olivia/Contestia.
  3. Refresh `docs/images/cockpit-preview.png` for the 2-column themeable UI.
