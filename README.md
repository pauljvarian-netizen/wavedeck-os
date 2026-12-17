# WaveDeck OS
**The open, cross-radio operating layer for modern spectrum listening and control.**

WaveDeck OS is a lightweight, headless radio daemon and modern browser-based cockpit built to unify transceivers, SDR receivers, and digital signal decoders—without legacy middleware like Hamlib, Flrig, or virtual audio cable spaghetti.

## Why WaveDeck OS?
* **Zero Legacy Middleware:** Talks directly to modern transceivers and SDRs over native serial, USB, and network protocols.
* **Hardware-Agnostic YAML Profiles:** Add support for new radios or receivers by defining simple YAML command maps in `/rigs`—no core C/Python recompilation required.
* **Headless Core + Modern UI:** Run the lightweight `wavedeckd` engine on a shack PC or Raspberry Pi, and control your spectrum from any modern browser with 60 FPS WebGL waterfalls.
* **Built for Everyone:** Designed for licensed amateur operators, shortwave listeners (SWLs), and spectrum enthusiasts alike.

## Architecture Overview
```text
[ Transceivers / SDRs ] <---> [ wavedeckd (Core Daemon) ] <---> [ WebSocket Event Bus ]
                                       ^                                  |
                                       |                                  v
                              [ /rigs/*.yaml ]              [ WaveDeck UI & Plugins ]
```

## Quick Start (Development)
*Coming in v0.1.0-alpha:*
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 core/wavedeckd.py --sim
```

## Contributing a Radio Profile
Own an Icom, Kenwood, Elecraft, Yaesu, or SDR receiver? Check `docs/RIG_PROFILE_SPEC.md` (coming next) to submit a YAML profile for your hardware.

## License
MIT License — Free to use, modify, and extend.
