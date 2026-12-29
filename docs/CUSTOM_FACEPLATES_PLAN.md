# WaveDeck OS — Faceplates & Modular Custom Rack Plan (v0.7.x)

## Architectural Baseline
- **Stack:** 100% Vanilla HTML5, CSS3, and ES6+ JavaScript (zero Node/npm/build tools).
- **Backend Compatibility:** Uses existing WebSocket (`ws://127.0.0.1:8765`) CAT commands and binary FFT frames (`0x41554430` Audio, RF Panadapter).
- **Theme Separation:** Main screen (`ui/index.html`) retains its 7 built-in themes; designed faceplates (`ui/custom.html`) render baked-in hardware finishes.
- **Operator Module Grouping:**
  1. **Readouts & Status (Informative):** VFOs, Telemetry Meters (1–4 Ch), Spectrum & Waterfall Scope, Rig & Audio Status Monitor.
  2. **Continuous Controls:** Main Flywheel, Dual-Concentric RF/AF Gain, RF Power (Knob/Slider), Tuning Step, IF Shift, Notch.
  3. **Command Keys:** Band & Mode Pad, Modern DSP/ATU Keys, Chrome Toggles, Custom Macros.

## Checksheet & Progress
- [x] **Phase 1 (`ui/index.html`):** Reordered top toolbar (`[Faceplates ▼] → [Themes] → [Layout] | [Setup] → [? Guide]`) and wired dynamic `[Faceplates ▼]` dropdown.
- [x] **Phase 2 (`ui/faceplate-presets.js` & `ui/custom.html`):** Multi-Preset Manager (`Save`, `Save As`, `Reset`, `Delete`), protected built-in presets (`Ol' Geezer's Radio`, `Modern Contest Rack`), and clean `Custom Build Starter` (`?mode=edit`).
- [x] **Phase 3A (`ui/rack-widgets-extra.js`):** Configurable **7-Segment LED VFO** (Amber/Red/Green/Blue), **1–4 Channel Telemetry** (Data Lines / LED Bars), **Spectrum & Waterfall Scope** (RF / Audio), **Rig & Audio Status Monitor**, **Dual-Concentric RF/AF Gain**, **RF Power** (Knob / Slider), **Band & Mode Pad**, and **Modern DSP/ATU Keys**.
- [x] **Phase 3B (Ergonomic Grouping):** Organized Swap Modal into **Readouts & Status (Informative)**, **Continuous Controls**, and **Command Keys**.
- [ ] **Phase 4 (Next Polish & User Customization):**
  - [ ] Add a **Chassis Finish selector** (`Dark Rack`, `Brushed Steel`, `Vintage Bakelite`) in `Edit Rack` mode for user-saved presets.
  - [ ] Add a **Custom Station Macro & App Launcher Bank** (`macro_bank`) under **Command Keys** so operators can program custom CAT macros or launch companion shack apps.
  - [ ] End-to-end live verification against `core/wavedeckd.py --sim` and merge `feat/modular-faceplates` into `main` / push to `zima`.
  - [ ] **Overhaul `Modern Contest Rack` Preset:** Make it a true contest/DX layout—live **RF Panadapter Waterfall** in `upperMain` (spotting pileups), high-contrast **7-Segment LED VFO** + **TX/SWR/Power Telemetry** in `upperStack`, and fast **Band-Hop / Split / VFO A↔B / Contest Macro Keys** on the apron.
