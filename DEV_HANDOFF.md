WaveDeck-OS Development Handoff

• Version: v0.9.0-beta
• Repo: https://github.com/pauljvarian-netizen/wavedeck-os
• Target Hardware / Stack: Linux Mint & Windows 11, Python backend (wavedeckd.py), HTML/JS frontend (ui/), Yaesu FTdx10, SDRplay RSP1B, QLog, WSJT-X, JS8Call.

Current State

• Audits Completed: All tracked core/, plugins/, ui/, scripts/, and docs/ files audited for RF safety and privacy (zero private IPs, usernames, or local paths).
• Completed Features & Fixes (Dec 30, 2026 — Phases 4, 5 & 6):
  - Modular Upper-Deck Layouts & Chassis Finishes (ui/custom.html, ui/faceplate-presets.js): Added Classic 70/30, 3-Column Rack, Eyebrow + 3-Bay, and Contest 60/40 + Eyebrow deck styles; Dark Rack, Brushed Steel, and Vintage Bakelite finishes; programmable 4-key/6-key Macro & App Banks (F1–F6); and JSON config export/import with automatic backup snapshots.
  - Smart FT8 Target Cards, 4-Step Auto-Sequencer & QLog UDP (ui/rack-plugins.js): Replaced raw text-only hunting with parsed FT8 Target Cards (POTA/SOTA/Reply badges, audio Hz pitch pills, SNR, and grid), one-click Work auto-sequencing (CALL -> REPORT -> R+RPT -> RR73), and direct ADIF 3.1.4 logging to QLog via UDP.
  - Forward-Looking Waterfall & "Find Clear Slot" (ui/rack-widgets-extra.js, ui/index.html): Added one-click "🎯 Clear Slot" TX placement (scanning 400–2800 Hz for the quietest gap), 300–3000 Hz passband curtains, 15-second UTC cycle gridlines, 1:1 dynamic canvas width scaling, and decoded FT8 callsign overlays on the audio waterfall.
  - Live POTA/SOTA Spot Feed & RF Waterfall Pins (plugins/pota_sota_spots.py, scripts/start.sh): Streams live Parks on the Air and Summits on the Air spots onto the WebSocket bus and renders 3-lane staggered, clickable callsign tags on the RF panadapter.
  - TX Band-Edge Guardrails & Auto-ALC Trim (plugins/tx_engine.py): Enforces US amateur band-edge limits (dial + audio offset) before keying and automatically trims audio drive if ALC exceeds threshold.

Next Priorities

1. On-air verification of the 4-step FT8 Auto-Sequencer + QLog UDP logging and POTA/SOTA spot pins.
2. Optional PSKReporter path-confidence badges ("Can I reach them?" SNR feedback) and multi-rig profile switching.
3. Responsive mobile/tablet remote shack layout refinements over WireGuard/Tailscale.

Session Rules

• Keep chats short and focused on a single file or task to avoid context lag.
• Use small, targeted diffs rather than full-file rewrites.
• Privacy: Never include private IP addresses, local usernames, or internal network details in handoff notes or public commits.
