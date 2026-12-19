# WaveDeck OS — Session Handoff Snapshot
* **Repo & Latest Tag:** `pauljvarian-netizen/wavedeck-os` (`v0.3.3`, branch `main`)
* **Station Hardware & OS:** Linux Mint, Yaesu FTdx10 (`/dev/ttyUSB0` @ 38400, `USB AUDIO  CODEC`), SDRplay RSP1B (`2.00 MSPS`, `if_output: false`)
* **Architectural Design Principle (3-Tier Mode Strategy):**
  1. **Tier 1 — Native Python/DSP Engines (Primary):** Zero legacy GUIs (`cw_decoder.py`, `ft8_decoder.py` [FT8/FT4/WSPR], `psk_rtty_decoder.py` [PSK31/RTTY], future `sstv_decoder.py`).
  2. **Tier 2 — Headless / Hidden Background Bridges:** Zero legacy windows shown (`qlog_logger.py` UDP `9876`, `js8_spots.py` TCP `2442`, future `fldigi_bridge.py` XML-RPC `7362` for Olivia/Contestia/Thor).
  3. **Tier 3 — External Companion Apps:** Connect strictly via WaveDeck's Hamlib `rigctld` TCP bridge (`127.0.0.1:4532`) (e.g., `Pat` + `VARA HF` Winlink).
* **Core Services & Cockpit QoL (`ui/index.html`, `scripts/start.sh`):**
  * Pre-flight conflict killer + exit trap (`scripts/start.sh`).
  * Mutually exclusive active decoder selector (`FT8`, `FT4`, `WSPR`, `CW`, `PSK31`, `RTTY`, `JS8Call`) with blue active highlights.
  * **Auto-Rig Mode Sync** (`CW-U` @ `700 Hz` for CW; `DATA-U` + Auto-DNR Off for digital) + optional band-aware **Auto-QSY** to mode watering holes.
  * **Interactive Per-Digit VFO Tuning** (mouse wheel per decade + click-to-type frequency) + **Audio Waterfall Controls** (`Floor`, `Contrast`, `TX=RX: LOCKED`).
  * **Click-to-Log QLog Bar** (`plugins/qlog_logger.py` -> ADIF 3.1.4 UDP `127.0.0.1:9876`).
  * **Synthetic Loopback Test Suite (`scripts/test_decoders.py`):** Offline DSP verification (`--noise`, `--offset`).
* **Next Planned Milestones:**
  1. **Phase C — Unified Click-to-Respond TX (Tier 1 Native):** Unified TX Reply Strip in `ui/index.html` + FTdx10 CAT `KY` CW keying + native BPSK31/RTTY audio TX + native `ft8code` FT8/FT4 TX.
  2. **Tier 2 Headless Bridges:** Auto-minimize JS8Call on launch + optional headless `fldigi` XML-RPC bridge for Olivia/Contestia.
  3. Refresh `docs/images/cockpit-preview.png` for the 2-column themeable UI.
