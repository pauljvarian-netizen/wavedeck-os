# WaveDeck OS
**The open, cross-radio operating layer for modern spectrum listening and control.**

WaveDeck OS is a lightweight, headless radio & SDR daemon (`wavedeckd`) paired with a modern browser-based glass cockpit—built to unify transceivers, SDR panadapters, and digital signal tools without legacy middleware like Hamlib, Flrig, or virtual audio cable spaghetti.

![WaveDeck OS Cockpit & 60 FPS Waterfall](docs/images/cockpit-preview.png)

## Key Features (v0.2.0-alpha)
* **Zero Legacy Middleware:** Talks directly to transceivers over native serial CAT and streams wideband IQ from SDRs via SoapySDR.
* **Hardware-Agnostic YAML Profiles (`/rigs`):** Add support for new radios or receivers by defining declarative YAML command maps—no core Python recompilation required.
* **60 FPS Panadapter & Waterfall:** Real-time spectrum analyzer and scrolling waterfall with span zoom (`50 kHz` to `2.00 MHz`), click-to-tune VFO sync, mouse-wheel tuning, mode passband overlay, peak hold, and Center/Fixed VFO tracking.
* **Built-In Hardware Safety & Watchdogs:** Automatic PTT unkey failsafe on WebSocket disconnect, `if_output` SDR front-end protection notices, and automatic SDR blanking during transmit.
* **USB Audio & TX Telemetry:** Detects transceiver USB audio codecs automatically and switches meter bars between RX S-Meter (`dBm`) and TX Power/ALC/SWR.

## Quick Start

```bash
git clone https://github.com/pauljvarian-netizen/wavedeck-os.git
cd wavedeck-os

# Create virtual environment (with system site packages for SoapySDR)
python3 -m venv --system-site-packages venv-host
source venv-host/bin/activate
pip install -r requirements.txt

# Launch in hardware-free simulation mode:
./scripts/start.sh rigs/ftdx10.yaml --sim

# Or launch with live hardware (default: Yaesu FTdx10 + SDRplay):
./scripts/start.sh
```
Open **`http://127.0.0.1:8080`** in your browser.

## Contributing a Radio Profile
Own an **Icom IC-7300**, **Kenwood TS-890S**, **Elecraft K4**, **Xiegu G90**, or another transceiver? Open a **[Rig Profile Issue](../../issues/new/choose)** or submit a pull request adding your YAML file to `/rigs` using `docs/RIG_PROFILE_SPEC.md`.

## License
MIT License — Free to use, modify, and extend.
