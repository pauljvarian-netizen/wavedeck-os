WaveDeck-OS Development Handoff

• Version: v0.7.1-beta
• Repo: https://github.com/pauljvarian-netizen/wavedeck-os
• Target Hardware / Stack: Linux Mint & Windows 11, Python backend (wavedeckd.py), HTML/JS frontend (ui/), Yaesu FTdx10, SDRplay RSP1B, QLog, WSJT-X, JS8Call.

Current State

• Local Dev Environment: Configured VS Code with venv-host Python interpreter, AGENTS.md project/RF-safety rules committed, and local Ollama (wavedeck-coder) connected via Continue extension for quick edits/audits.
• Audits Completed: wavedeckd.py audited against AGENTS.md (clean, no issues found).
• Recent Fixes (Dec 26, 2026): Synced station callsign/grid to TX macro bar on startup (ui/index.html) and fixed BPSK31/RTTY TX gain args and PipeWire/PulseAudio USB Audio CODEC analog-stereo sink routing (plugins/tx_engine.py).
• Active Features: Click-and-swap faceplate builder (ui/custom.html) in progress; Windows 11 compatibility verification ongoing.

Next Priorities

1. Audit ui/custom.html and remaining UI modules against AGENTS.md standards.
2. Complete testing and polish on the click-and-swap faceplate builder.
3. Finish Windows 11 verification checks.

Session Rules

• Keep chats short and focused on a single file or task to avoid context lag.
• Use small, targeted diffs rather than full-file rewrites.
• Privacy: Never include private IP addresses, local usernames, or internal network details in handoff notes or public commits.