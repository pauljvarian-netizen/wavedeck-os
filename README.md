# WaveDeck OS
**The open, cross-radio operating layer for modern spectrum listening and control.**

WaveDeck OS is a lightweight, headless radio & SDR daemon (`wavedeckd`) paired with a modern browser-based glass cockpit—built to unify transceivers, SDR panadapters, and digital signal tools without legacy middleware like Flrig or virtual audio cable spaghetti.

![WaveDeck OS Cockpit & 60 FPS Waterfall](docs/images/cockpit-preview.png)

## Why WaveDeck OS?
Amateur radio software has been trapped for decades in 1990s desktop UI paradigms, vendor-locked black boxes, and brittle chains of virtual COM ports and audio cables. **WaveDeck OS** is built on a different philosophy:

* **Zero Legacy Bloat:** Native serial/CI-V rig profiles and SoapySDR integration replace tangled middleware stacks—while still exposing a clean `rigctld` TCP bridge (`127.0.0.1:4532`) for existing loggers.
* **Browser-First Glass Cockpit:** Your radio interface shouldn't be locked to one toolkit or monitor. Run WaveDeck OS on Linux, Windows, or macOS, view it in any modern browser, or reskin the cockpit with custom HTML/CSS faceplates (`ui/custom.html`).
* **Open & Extensible by Design:** Every component talks over a documented, versioned WebSocket event bus (`docs/ARCHITECTURE.md`), making it easy to add new YAML rig profiles, DSP plugins, or external hardware bridges without touching core daemon code.
* **Forward-Looking, Never Locked In:** Built to evolve toward native multi-mode digital operation, multi-rig switching, and remote shack access—100% open source under the MIT License.

## Key Features (v0.6.0-beta)
* **Zero Legacy Middleware:** Talks directly to transceivers over native serial CAT and streams wideband IQ from SDRs via SoapySDR, while exposing a built-in `rigctld`-compatible TCP bridge (`127.0.0.1:4532`) for external loggers and modems.
* **Hardware-Agnostic YAML Profiles (`/rigs`):** Add support for new radios or receivers by defining declarative YAML command maps—no core Python recompilation required.
* **60 FPS Panadapter & Waterfall:** Real-time RF spectrum analyzer and scrolling waterfall (`50 kHz` to `2.00 MHz` span) plus a `0–3500 Hz` USB audio sub-waterfall with click-to-tune VFO sync, mouse-wheel tuning, mode passband overlay, peak hold, and Center/Fixed VFO tracking.
* **Built-In Hardware Safety & Watchdogs:** Automatic PTT unkey failsafe on WebSocket disconnect, `if_output` SDR front-end protection notices, and automatic SDR blanking during transmit.
* **USB Audio & TX Telemetry:** Detects transceiver USB audio codecs automatically and switches meter bars between RX S-Meter (`dBm`) and TX Power/ALC/SWR.
* **Customizable Glass Cockpit (`/ui`):** Responsive widescreen layout with selectable visual themes (*Modern Slate*, *Amber CRT*, *Steampunk Brass*, *Field Day*), toggleable panel drawers, and a blank starter faceplate (`ui/custom.html`) for custom station overlays.

## Native Two-Way Digital & CW (v0.6.0-beta)
* **Full Two-Way FT8 Station:** 79-tone 8-GFSK TX (`ft8code`), UTC slot scheduler, dual-pane Band Activity + Replies console, 4-step Auto-Sequencer, and `Drive` ALC control.
* **Native RX/TX Engines:** FT8, FT4, WSPR, 4ms Goertzel CW, Squaring-AFC BPSK31, and ATC RTTY.
* **Direct QLog Integration:** Click any callsign to log ADIF 3.1.4 via UDP (`127.0.0.1:9876`).

## Digital Modes & Modularity
WaveDeck OS keeps its core lightweight and self-contained by separating **embedded decoders** from **optional companion app bridges**:

* **Built-In / Headless Decoders (No External GUI Required):**
  * **CW (Morse):** Native Python audio DSP decoder (`plugins/cw_decoder.py`) aligned to your RX audio cursor.
  * **FT8:** Standalone headless decoder (`plugins/ft8_decoder.py`) driven by `/usr/bin/jt9` on 15-second UTC boundaries, plotting staggered callsign tags across both waterfalls.
  * **PSK31 / RTTY:** Native embedded DSP decoders in `/plugins`.
* **Optional Companion Bridges (`/plugins`):**
  * **JS8Call (`plugins/js8_spots.py`):** JS8Call is not embedded in WaveDeck OS because it does not ship a standalone CLI modem binary. Instead, when JS8Call is running alongside WaveDeck OS (`127.0.0.1:4532` CAT + TCP `2442` API), WaveDeck automatically mirrors JS8 spots onto your waterfalls, displays incoming messages, and provides an in-cockpit JS8 launch & TX message bar.
  * **WSJT-X (`plugins/wsjtx_spots.py`):** Optional UDP spot bridge if you run external WSJT-X for FT8/FT4 transmitting.

## Supported Radio Profiles (`/rigs`)
* **Yaesu FTdx10 (`rigs/ftdx10.yaml`)** — Verified on hardware (ASCII CAT, `38400` baud)
* **Yaesu FT-710 (`rigs/ft710.yaml`)** — ASCII CAT (`38400` baud)
* **Kenwood TS-890S (`rigs/ts890s.yaml`)** — ASCII CAT (`115200` baud, 11-digit VFO)
* **Icom IC-7300 (`rigs/ic7300.yaml`)** — Native binary CI-V hex (`115200` baud, address `0x94`)
* **Xiegu G90 (`rigs/g90.yaml`)** — Native binary CI-V hex (`19200` baud, address `0x70`)

## Quick Start

```bash
git clone https://github.com/pauljvarian-netizen/wavedeck-os.git
cd wavedeck-os

# Create virtual environment (with system site packages for SoapySDR)
python3 -m venv --system-site-packages venv-host
source venv-host/bin/activate
pip install -r requirements.txt

# (Optional, Linux) Configure dialout serial permissions & passwordless SDRplay service refresh:
./scripts/setup_linux_permissions.sh

# Launch in hardware-free simulation mode:
./scripts/start.sh rigs/ftdx10.yaml --sim

# Or launch with live hardware (default: Yaesu FTdx10 + SDRplay):
./scripts/start.sh
```
Open **`http://127.0.0.1:8080`** in your browser.

### One-Click Desktop Launchers (`/launchers`)
* **Linux:** Run `./launchers/install_linux_desktop.sh` once to create a **WaveDeck OS** shortcut on your Desktop and Application Menu (`launchers/stop_wavedeck.sh` cleanly stops background processes).
* **Windows 10/11 *(Community-Tested)*:** Double-click `launchers\start_wavedeck_silent.vbs` to launch the daemon silently and open the cockpit in your default browser.

## Contributing a Radio Profile
Own an **Icom IC-7300**, **Kenwood TS-890S**, **Elecraft K4**, **Xiegu G90**, or another transceiver? Open a **[Rig Profile Issue](../../issues/new/choose)** or submit a pull request adding your YAML file to `/rigs` using `docs/RIG_PROFILE_SPEC.md`.

## Architecture & Event Bus (`v1.0`)
See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the frozen WebSocket JSON/binary protocol (`ws://127.0.0.1:8765`), hardware safety watchdogs, and plugin integration rules.

## License
MIT License — Free to use, modify, and extend.

### QLog UDP Logging (`plugins/qlog_logger.py`)
* Click any decoded callsign in the Digital Decoders console to populate the QLog bar and send ADIF 3.1.4 records via UDP to QLog's default FLDigi ADIF port (`127.0.0.1:9876`).

### Operator Rig-Mode & Filter Setup (Best Decoder Copy)

| WaveDeck Decoder | Required Rig Mode | Audio Waterfall Offset | Notes |
| :--- | :--- | :--- | :--- |
| **CW Decoder** | `CW-U` / `CW-L` | `600–750 Hz` (match rig pitch) | Narrow CW roofing filter prevents wide passband noise from swamping Morse dits/dahs |
| **Native FT8 / JS8Call** | `DATA-U` | `500–3000 Hz` | Uses flat 3 kHz digital passband with speech processor/DNR off |
| **Native PSK31 / RTTY** | `DATA-U` | `1000–2500 Hz` (right-click trace) | Squaring AFC tracks ±30 Hz around green RX cursor |

### Synthetic Decoder Verification (`scripts/test_decoders.py`)
Run `python3 scripts/test_decoders.py` anytime (no radio required) to verify CW, BPSK31, and RTTY DSP decoding against synthetic noisy/offset test signals.
