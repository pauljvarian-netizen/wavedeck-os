WaveDeck-OS Development Handoff

• Version: v0.7.1-beta
• Repo: https://github.com
• Target Hardware / Stack: Linux Mint & Windows 11, Python backend (wavedeckd.py), HTML/JS frontend (ui/), Yaesu FTdx10, SDRplay RSP1B, QLog, WSJT-X, JS8Call.

Current State

• Local Dev Environment: Configured VS Code with venv-host Python interpreter, AGENTS.md project/RF-safety rules committed, and local Ollama (wavedeck-coder) connected via Continue extension for quick edits/audits.
• Audits Completed: wavedeckd.py, rigs/ftdx10.yaml, ui/index.html, and ui/custom.html audited against AGENTS.md (clean, zero private IPs/paths, bus.shutdown & dynamic host WS support verified).
• Completed Features & Fixes (Dec 26, 2026):
  - Synced station callsign/grid to TX macro bar on startup (ui/index.html) and fixed BPSK31/RTTY TX gain args and PipeWire/PulseAudio USB Audio CODEC analog-stereo sink routing (plugins/tx_engine.py).
  - Completed modular click-and-swap faceplate builder (ui/custom.html) featuring the "Ol' Geezer's Radio" vintage rack preset (11-band illuminated slide-rule dial, 8-digit Nixie VFO, backlit analog sector meter, weighted flywheel, rotary selectors, 3D chrome bat-handle toggles, and persistent slot swapping), linked directly from ui/index.html ("★ Ol' Geezer").
  - Added interactive RIGCTLD :4532 TCP bridge status/toggle modal and collapsible live CAT trace panel in ui/custom.html, plus screenshot showcase in README.md (docs/images/ol-geezers-radio.png).
  - Optimized serial CAT polling in core/wavedeckd.py (off-loop threaded polling, input buffer flush, staggered secondary reads, 75ms VFO loop) and added FTdx10 IF Shift (IS00) and Manual Notch (BP00/BP01) write commands in rigs/ftdx10.yaml.

Next Priorities

1. Expand ui/custom.html widget catalog (7-segment LED VFO, dual-concentric RF/AF Gain knobs, RF Power control, VFO A/B swap, and live SDR waterfall module).
2. Add a multi-preset layout manager to ui/custom.html so operators can save and switch between named faceplates (e.g., Ol' Geezer's Radio, Contest CW, Minimalist FT8).
3. Complete remaining Windows 11 verification checks.

Session Rules

• Keep chats short and focused on a single file or task to avoid context lag.
• Use small, targeted diffs rather than full-file rewrites.
• Privacy: Never include private IP addresses, local usernames, or internal network details in handoff notes or public commits.
