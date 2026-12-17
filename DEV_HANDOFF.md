# WaveDeck OS — Session Handoff Snapshot
* **Repo & Latest Tag:** `pauljvarian-netizen/wavedeck-os` (`v0.2.5`, branch `main`)
* **Station Hardware & OS:** Linux Mint, Yaesu FTdx10 (`/dev/ttyUSB0` @ 38400, `USB AUDIO  CODEC`), SDRplay RSP1B (`2.00 MSPS`, `if_output: false`)
* **Core Services (`scripts/start.sh`):**
  * `core/wavedeckd.py` — HTTP UI (`http://127.0.0.1:8080`), WebSocket Event Bus (`ws://127.0.0.1:8765`), Hamlib `rigctld` TCP bridge (`127.0.0.1:4532`), ASCII CAT + native binary CI-V hex framing (`framing: civ_hex`).
  * `core/sdr_engine.py` — Threaded SoapySDR FFT stream.
  * `core/audio_engine.py` — `0–3500 Hz` USB audio sub-waterfall (`AUD0` binary frames).
* **Supported Rig Profiles (`/rigs`):** `ftdx10.yaml` (verified on hardware), `ft710.yaml`, `ts890s.yaml`, `ic7300.yaml`, `g90.yaml`.
* **Plugins (`/plugins`):**
  * `cw_decoder.py` — Embedded native Python CW decoder with auto-reconnect.
  * `ft8_decoder.py` — Embedded headless FT8 decoder via `/usr/bin/jt9` (14s aligned capture).
  * `js8_spots.py` — Optional JS8Call companion bridge (TCP `2442` RX/TX + in-cockpit launch & TX bar).
  * `wsjtx_spots.py` — Optional WSJT-X UDP bridge.
* **UI (`ui/`):** `index.html` (2-column widescreen layout with stacked RF/audio waterfalls, 80m–6m band bar, 4 visual themes, panel visibility toggles) + `custom.html` (blank starter faceplate).
* **Next Planned Milestones:**
  1. QLog UDP logging plugin (click decoded callsign -> log to QLog).
  2. Native embedded PSK31 / RTTY decoder plugin in `/plugins`.
  3. Refresh `docs/images/cockpit-preview.png` for the new 2-column themeable UI.
