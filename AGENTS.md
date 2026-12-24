# WaveDeck OS — AI Coding Rules (`AGENTS.md`)

## 1. Core Architecture & Constraints
- **Zero Legacy Middleware:** Never introduce Hamlib, `flrig`, `fldigi`, or external virtual audio cable dependencies. Use native serial/CI-V YAML profiles (`rigs/`), SoapySDR (`core/sdr_engine.py`), and `asyncio` (`core/wavedeckd.py`).
- **Event Bus Contract:** All components communicate over the local WebSocket bus (`ws://127.0.0.1:8765`). Maintain compatibility with the `rigctld` TCP bridge (`127.0.0.1:4532`) and QLog UDP logging (`127.0.0.1:9876`).
- **Frontend Stack:** Use vanilla HTML5, CSS3, and ES6+ JavaScript (`ui/`). Never introduce React, Vue, Node/npm build steps, or heavy CSS frameworks.
- **Cross-Platform Parity:** Keep Python backend paths, serial handling, and launcher logic compatible with both Linux (primary) and Windows 10/11.

## 2. Hardware & RF Safety (Non-Negotiable)
- **PTT Failsafe:** Any code touching transmit (`TX`) or keying must preserve automatic PTT unkey watchdogs on WebSocket disconnect or daemon error.
- **SDR Blanking:** Preserve automatic SDR front-end blanking/muting during transmit.
- **Dual-UART COM Ports (Windows):** Never open Standard COM ports that assert DTR/RTS PTT lines; default to Enhanced CAT ports.

## 3. Coding & Output Style
- **Small, Targeted Diffs:** Provide only the updated function(s) or minimal patch with 3 lines of context—do not rewrite entire large files (`ui/index.html`, `core/wavedeckd.py`) unless explicitly asked.
- **One Task at a Time:** Implement and verify one isolated change before moving to the next.
- **Sanitization Rule:** Never include private IP addresses, local usernames, hostnames, or local network paths in code, comments, logs, or documentation.
