# WaveDeck OS — Faceplates & Modular Custom Rack Plan (v0.7.x)

## Architectural Baseline
- **Stack:** 100% Vanilla HTML5, CSS3, and ES6+ JavaScript (zero Node/npm/build tools).
- **Backend Compatibility:** Uses existing WebSocket (`ws://127.0.0.1:8765`) CAT commands (`SET_FREQ`, `SET_MODE`, `RIG_ACTION`).
- **Theme Separation:** Main screen (`ui/index.html`) retains its 7 built-in themes; designed faceplates (`ui/custom.html`) render baked-in hardware finishes.

## Checksheet & Progress
- [x] **Phase 1 (`ui/index.html`):** Reordered top toolbar (`[Faceplates ▼] → [Themes] → [Layout] | [Setup] → [? Guide]`) and wired dynamic `[Faceplates ▼]` dropdown.
- [x] **Phase 2 (`ui/faceplate-presets.js` & `ui/custom.html`):** Added Multi-Preset Manager (`Save`, `Save As`, `Reset`, `Delete`), protected built-in presets (`Ol' Geezer's Radio`, `Modern Contest Rack`), and clean `Custom Build Starter` (`?mode=edit`).
- [x] **Phase 3A (`ui/rack-widgets-extra.js`):** Built configurable **7-Segment LED VFO** (Amber/Red/Green/Ice Blue), **1–4 Channel Telemetry** (Data Lines / LED Bars), **Dual-Concentric RF/AF Gain**, **RF Power** (Knob / Slider), **Band & Mode Pad**, **Modern DSP/ATU Keys**, and **Open Rack Bays**.
- [ ] **Phase 3B (Testing & Refinement):**
  - [ ] Test all widgets live against `core/wavedeckd.py --sim` (verify `SET_FREQ`, `set_rf_gain`, `set_af_gain`, `set_rf_power`, `atu_tune`).
  - [ ] Add modern `upperMain` options (e.g., **Custom Station Macros & App Launcher Bank**) so `upperMain` isn't limited to the 9-band slide-rule dial or Band/Mode pad.
  - [ ] Add a **Chassis Finish selector** (`Dark Rack`, `Brushed Steel`, `Vintage Bakelite`) in `Edit Rack` mode for user-saved presets.
