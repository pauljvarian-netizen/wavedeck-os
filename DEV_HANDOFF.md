WaveDeck-OS Development Handoff

• Version: v0.9.1-beta
• Repo: https://github.com/pauljvarian-netizen/wavedeck-os
• Target Hardware / Stack: Linux Mint & Windows 11, Python backend (wavedeckd.py), HTML/JS frontend (ui/), Yaesu FTdx10, SDRplay RSP1B, WSJT-X (jt9/ft8code), JS8Call.

Current State

• Audits Completed: All tracked core/, plugins/, ui/, scripts/, and docs/ files audited for RF safety and privacy (zero private IPs, usernames, or local paths). On-air FT8 QSOs verified end-to-end on Yaesu FTdx10 with native ADIF logging.
• Completed Features & Fixes (Jan 2, 2027):
  - Yaesu Rig Profiles & Base CAT Schema (`rigs/base/yaesu_ascii_9digit.yaml`, `rigs/ftdx101mp.yaml`, `rigs/ftx1_field.yaml`, `rigs/ftx1_optima.yaml`, `rigs/ft991a.yaml`): Verified and validated all 25 rig profiles; re-based `ft991a.yaml` onto `base/yaesu_ascii_9digit.yaml`, verified FTX-1 `PC1`/`PC2` power and `SV;` VFO swap inheritance, and promoted shared `IS0` (IF Shift) and `BP0` (Notch) write commands into the 9-digit Yaesu base profile.
  - First-Run & Simulation Onboarding Guide (`ui/index.html`): Auto-opens the `? Guide` drawer on first-time installs (`!configured`) and `--sim` runs with a prominent *Start Here: Station & Radio Setup* card, plus an interactive 5-step spotlight tour covering the `Setup` button, transceiver profile, serial/COM port safety, SDR panadapter driver, and `rigctld` TCP bridge (`127.0.0.1:4532`).
  - Daemon Simulation State & Knob Legibility (`core/wavedeckd.py`, `ui/custom.html`, `ui/rack-widgets-extra.js`): Added `if_shift` and `notch` state tracking in `--sim` mode, increased mouse-wheel step responsiveness (`100 Hz`/step on IF Shift and Notch, `0.10`/step on Dial Dimmer), enlarged knob canvases and typography (`10px`–`12px`), and added high-contrast dark digital readout pills to `if_shift`, `notch_knob`, `dual_knob` (RF/AF gain), and `rf_power`.
• Completed Features & Fixes (Dec 30, 2026 — Phases 4–7):
  - Native ADIF 3.1.4 Logbook & Operating Intelligence (plugins/qlog_logger.py, ui/rack-plugins.js): Built a self-contained ADIF logbook engine (`logs/wavedeck_qso.adi`, git-ignored) with live WebSocket history sync (`qlog.fetch` / `qlog.history`), an in-cockpit `Logbook` tab (live QSO/Grid/Band counters + 1-click `.adi` export for LoTW/QRZ/POTA), strict Maidenhead `GRIDSQUARE` validation, duplicate-QSO suppression, and optional background UDP forwarding (`127.0.0.1:9876`).
  - Real-Time `B4` & `NEW GRID` Target Card Badges + Unified Cockpit (ui/rack-plugins.js, ui/index.html): Cross-references live FT8 callers against logged QSOs in real time (`B4` dupe pills and `NEW GRID` highlights), displays a live `ACTIVE QSO` transcript, and unifies `ui/index.html` and `ui/custom.html` onto the single `rack-plugins.js` digital cockpit.
  - Exact 30-Second UTC Slot Lock & Single-Shot `RR73` Sign-Off (plugins/tx_engine.py, ui/rack-plugins.js): Locks FT8 retry sequences to exact 30.0s UTC slot boundaries (`first_slot + (c - 1) * 2`) with immediate reply preemption on `REPORT`/`RR73` stages and single-shot (`repeat: 1`) final `RR73`/`73` sign-off.
  - Smooth AF/RF Gain Sliders & Modular Upper-Deck Layouts (ui/rack-widgets-extra.js, ui/custom.html, ui/faceplate-presets.js): Upgraded `dual_knob` to calibrated `AF VOL` / `RF GAIN` sliders with full `0–255` CAT scaling; added Classic 70/30, 3-Column Rack, Eyebrow + 3-Bay, and Contest 60/40 + Eyebrow layouts; Dark Rack, Brushed Steel, and Vintage Bakelite finishes; programmable Macro Banks (`F1–F6`); and JSON preset export/import with auto-backup snapshots.
  - Forward-Looking Waterfall, POTA/SOTA Pins & TX Guardrails (ui/rack-widgets-extra.js, plugins/pota_sota_spots.py, plugins/tx_engine.py): Added one-click "🎯 Clear Slot" TX placement, 300–3000 Hz passband curtains, 15s UTC cycle gridlines, decoded callsign overlays, live POTA/SOTA spot pins on the RF panadapter, US amateur band-edge TX guardrails, and automatic ALC drive trim.

Next Priorities

1. Optional PSKReporter path-confidence badges ("Can I reach them?" live SNR feedback) and POTA/SOTA park reference (`SIG_INFO`) auto-enrichment in ADIF records.
2. Multi-rig profile quick-switching from the cockpit header.
3. Responsive mobile/tablet remote shack layout refinements over WireGuard/Tailscale.

Session Rules

• Keep chats short and focused on a single file or task to avoid context lag.
• Use small, targeted diffs rather than full-file rewrites.
• Privacy: Never include private IP addresses, local usernames, or internal network details in handoff notes or public commits.
