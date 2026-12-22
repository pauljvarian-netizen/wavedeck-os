# WaveDeck OS — Developer & Release Handoff

## Project Overview
* **Project:** WaveDeck OS — Browser-based amateur radio station cockpit for HF transceivers and SDR panadapters
* **Repository:** https://github.com/pauljvarian-netizen/wavedeck-os
* **Current Release / Branch:** `v0.7.0-beta` tagged on GitHub (`main` ahead at `a7f9a1e` with Visual Setup Modal, Type-to-Tune HUD, Band-Plan Ribbon, Safe Shutdown, and Layout Customizer)
* **Primary Test Station:** Linux Mint, Yaesu FTdx10 (USB CAT + Audio CODEC), SDRplay RSP1B (SoapySDR), QLog (UDP logging)

---

## Architecture & Current Features (`main` / Post-`v0.6.0-beta`)
* **Headless Core Daemon (`core/wavedeckd.py`):**
  * Frozen `v1.0` WebSocket event bus (`ws://127.0.0.1:8765`) with `"v": 1` envelope and `bus.hello` handshake (`docs/ARCHITECTURE.md`) + HTTP UI server (`http://127.0.0.1:8080`)
  * Cross-radio YAML rig profiles supporting `ascii` (Yaesu, Kenwood) and native binary `civ_hex` with BCD conversion (Icom, Xiegu)
  * PTT disconnect watchdog, `if_output` SDR front-end protection, and `--sim` hardware-free simulation mode
* **SDR & Audio Engines:**
  * `core/sdr_engine.py`: 60 FPS SoapySDR waterfall with **Low-IF offset tuning (`+62.5 kHz` / 32 bins)** to eliminate zero-IF DC spikes, **per-band LNA/gain memory** (`rigs/sdr_band_memory.json`, synced via `SET_SDR_GAIN`), span/zoom controls, noise floor, contrast/range, peak hold, passband overlay, and TX=RX lock toggle
  * `core/audio_engine.py`: 48 kHz USB audio engine
* **Built-In Modes, Wideband Skimmer & Companion Bridges (`plugins/`):**
  * **Built-In:** FT8, FT4, WSPR, CW, PSK31, RTTY with UDP QSO logging to QLog (`127.0.0.1:9876`)
  * **Wideband Skimmer (`plugins/wideband_skimmer.py`):** Scans the full `2.00 MHz` RF spectrum stream for out-of-passband CW/DIGI/SSB peaks, publishes click-to-QSY `spot.rf` tags (`Skimmer: ON/OFF` toggle), and streams JSON `skimmer.scan` snapshots on UDP port `7373`
  * **Companion Bridges:** JS8Call TCP/UDP bridge (`plugins/js8_spots.py`) with in-cockpit launch/TX controls + WSJT-X UDP spot bridge (`plugins/wsjtx_spots.py`)
* **One-Click Desktop Launchers (`launchers/` & `scripts/`):**
  * `launchers/install_linux_desktop.sh`, `launchers/start_wavedeck.sh`, and `launchers/stop_wavedeck.sh` for silent background startup and browser launch
  * `scripts/setup_linux_permissions.sh` (optional `dialout` group + passwordless `sdrplay` service refresh) and TTY-aware `scripts/start.sh`
  * Windows 10/11 one-click setup (`launchers/setup_windows.bat`), launchers (`start_wavedeck.bat`, `stop_wavedeck.bat`, `start_wavedeck_silent.vbs`), and OS-gated `sounddevice` RX/TX audio (`os.name == "nt"`)
* **Browser Cockpit (`ui/`):**
  * **Damped-Needle Analog Telemetry Meter (`ui/analog_meter.js`):** 60 FPS spring-damped S / Power / SWR meter with peak hold and `AUTO / S-METER / POWER / SWR` scale switching
  * **Themes, Ergonomics & Safety (`ui/index.html` & `core/setup_manager.py`):**
    * **Visual Station & Rig Setup Modal (`Setup`):** Auto-opens on first run (`N0CALL`), lists `Hardware-Free Demo Mode (--sim)` first plus all `/rigs` YAML profiles, auto-detects live USB/COM serial ports, and saves to git-ignored `config/station.json`.
    * **Panadapter Overlays & Direct Entry:** Color-coded `160m–6m` CW/DIGI/SSB band-plan ribbon, live frequency/dBm crosshair HUD, Type-to-Tune direct keypad entry (`Enter` to QSY), and shack hotkeys (`Up/Down` step, `M` mode cycle, `Esc` TX abort).
    * **Safe Lifecycle:** In-cockpit `Shutdown` button (`bus.shutdown`) + 60-second zero-UI-tab auto-release watchdog so serial/SDR ports never stay locked.
    * **Themes & Layout:** *Modern Slate*, *Amber CRT*, *Steampunk Brass*, *Field Day*, and **Nixie Tube** VFO theme; `Layout` drawer with presets (`Standard`, `Contest / SSB`, `Digital / FT8`), column switcher, and card drag-and-drop.

---

## Community Launch Status
* **GitHub:** `v0.6.0-beta` published; `README.md` updated with the *"Why WaveDeck OS?"* manifesto and launcher docs; `docs/ARCHITECTURE.md` locked to `v1.0`.
* **QRZ Forums:** Launch announcement formatted with cockpit screenshot and submitted to Amateur Radio News (pending moderator approval).
* **Facebook Amateur Radio Groups:** Photo-post draft prepared (GitHub repository URL staged for the first comment to avoid reach suppression).
* **Reddit:** Reviewed account requirements and new-account filters for `r/amateurradio` and `r/RTLSDR`.

---

## Next Priorities (Tier 4 & Rollout)
1. **UX Polish & Outreach Follow-Through:**
   * Replace HTML5 card drag-and-drop in `Layout` with intuitive one-click `↑ / ↓ / ⇄` panel-move buttons.
   * Publish the Facebook group announcement and monitor QRZ Forums approval/comments.
2. **External Pi/NUC Analog Bridge (Out-of-Core):**
   * Keep vintage/analog transceiver support strictly outside WaveDeck OS core; prototype a standalone Raspberry Pi / NUC hardware bridge that connects as a standard `v1.0` WebSocket client (`ws://127.0.0.1:8765`).
3. **Long-Term Roadmap & Community Rig Profiles:**
   * Triage community-submitted YAML rig profiles and revisit long-range goals (native multi-mode polish, multi-rig switching, remote shack access) quarterly.

---

## Recent Session Updates (Dec 21, 2026)
* **Hardware Requirements & Remote Access Docs:** Added minimum/recommended host specs and LAN/Tailscale VPN setup instructions to `README.md` and `docs/REMOTE_SETUP.md`.
* **TX Heartbeat & TOT Safety Watchdogs (`core/wavedeckd.py` & `ui/index.html`):** Added a `3.0s` `PING` heartbeat watchdog (`heartbeat: true` on `PTT`) and `180s` global TOT ceiling with `rig.watchdog` safety alerts.
* **Optional On-Demand Remote Voice (`core/audio_engine.py`, `core/wavedeckd.py`, `ui/index.html`):** Added zero-dependency `16 kHz` WebAudio RX/TX streaming (`PCM0` / `TXA0` binary frames via `AUDIO_STREAM` opt-in) and fixed `scripts/start.sh --sim` argument handling.
