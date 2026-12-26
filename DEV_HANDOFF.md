WaveDeck-OS Development Handoff

• Version: v0.7.1-beta
• Repo: https://github.com/pauljvarian-netizen/wavedeck-os
• Target Hardware / Stack: Linux Mint & Windows 11, Python backend (wavedeckd.py), HTML/JS frontend (ui/), Yaesu FTdx10, SDRplay RSP1B, QLog, WSJT-X, JS8Call.

Current State

• Local Dev Environment: Configured VS Code with venv-host Python interpreter, AGENTS.md project/RF-safety rules committed, and local Ollama (wavedeck-coder) connected via Continue extension for quick edits/audits.
• Audits Completed: wavedeckd.py, rigs/ftdx10.yaml, ui/index.html, and ui/custom.html audited against AGENTS.md (clean, zero private IPs/paths, bus.shutdown & remote host support verified).
• Recent Fixes & Features (Dec 26, 2026):
  - Synced station callsign/grid to TX macro bar on startup (ui/index.html) and fixed BPSK31/RTTY TX gain args and PipeWire/PulseAudio USB Audio CODEC analog-stereo sink routing (plugins/tx_engine.py).
  - Built modular click-and-swap faceplate builder (ui/custom.html) with the "Ol' Geezer's Radio" vintage rack preset (11-band illuminated slide-rule dial, 8-digit Nixie VFO, amber analog sector meter, weighted flywheel, rotary switches, and 3D chrome bat-handle toggles) plus top-bar switcher in ui/index.html.
  - Added interactive RIGCTLD :4532 TCP bridge status/toggle modal and collapsible live CAT trace panel in ui/custom.html.
  - Optimized serial CAT polling in core/wavedeckd.py (off-loop threaded polling, input buffer flush, staggered secondary reads, 75ms VFO loop) and added FTdx10 IF Shift (IS00) and Manual Notch (BP00/BP01) write commands in rigs/ftdx10.yaml.

Next Priorities

1. Audit ui/custom.html and remaining UI modules against AGENTS.md standards.
2. Expand ui/custom.html widget catalog (Digital LED VFO, dual-concentric RF/AF Gain knobs, live SDR waterfall module) and multi-preset layout manager.
3. Finish Windows 11 verification checks.

Session Rules

• Keep chats short and focused on a single file or task to avoid context lag.
• Use small, targeted diffs rather than full-file rewrites.
• Privacy: Never include private IP addresses, local usernames, or internal network details in handoff notes or public commits.
