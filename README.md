# WaveDeck OS

[![WaveDeck OS CI](https://github.com/pauljvarian-netizen/wavedeck-os/actions/workflows/ci.yml/badge.svg)](https://github.com/pauljvarian-netizen/wavedeck-os/actions/workflows/ci.yml)
**The open, cross-radio operating layer for modern spectrum listening and control.**

WaveDeck OS is a lightweight, headless radio & SDR daemon (`wavedeckd`) paired with a modern browser-based glass cockpit—built to unify transceivers, SDR panadapters, and digital signal tools without legacy middleware like Flrig or virtual audio cable spaghetti.

![WaveDeck OS Cockpit & 60 FPS Waterfall](docs/images/cockpit-preview.png)

## Quick Download for Testers (Windows & Linux — No Git Required)

New to GitHub? You do **not** need `git` or developer tools to test WaveDeck OS:

1. **Download the Release ZIP:** Click [**Download WaveDeck-OS-v0.9.1-beta.zip**](../../releases/latest/download/WaveDeck-OS-v0.9.1-beta.zip) *(or view the [Release Notes](../../releases/latest))*.
2. **Extract the Folder:** Right-click the downloaded ZIP file and choose **Extract All...** (Windows) or **Extract Here** (Linux).
3. **Run the One-Click Installer:**
   - **Windows 10 / 11:** Double-click **`install_windows.bat`** inside the extracted folder. It installs dependencies, creates a **WaveDeck OS** Desktop shortcut, and opens the cockpit in your browser.
   - **Linux (Mint / Ubuntu / Debian):** Right-click **`install_linux.sh`** -> **Run as a Program** (or run `./install_linux.sh` in a terminal). It configures USB serial permissions, sets up the environment, creates your Desktop icon, and opens the cockpit.

*(No radio plugged in yet? Just pick **Hardware-Free Demo Mode (`--sim`)** in the **Setup** menu when the cockpit opens!)*

---

## Why WaveDeck OS?
Amateur radio software has been trapped for decades in 1990s desktop UI paradigms, vendor-locked black boxes, and brittle chains of virtual COM ports and audio cables. **WaveDeck OS** is built on a different philosophy:

* **Zero Legacy Bloat:** Native serial/CI-V rig profiles and SoapySDR integration replace tangled middleware stacks—while still exposing a clean `rigctld` TCP bridge (`127.0.0.1:4532`) for existing loggers.
* **Browser-First Glass Cockpit:** Your radio interface shouldn't be locked to one toolkit or monitor. Run WaveDeck OS on Linux, Windows, or macOS, view it in any modern browser, or reskin the cockpit with custom HTML/CSS faceplates (`ui/custom.html`).
* **Open & Extensible by Design:** Every component talks over a documented, versioned WebSocket event bus (`docs/ARCHITECTURE.md`), making it easy to add new YAML rig profiles, DSP plugins, or external hardware bridges without touching core daemon code.
* **Forward-Looking, Never Locked In:** Built to evolve toward native multi-mode digital operation, multi-rig switching, and remote shack access—100% open source under the MIT License.

## Key Features (v0.9.1-beta)
* **Zero Legacy Middleware:** Talks directly to transceivers over native serial CAT and streams wideband IQ from SDRs via SoapySDR, while exposing a built-in `rigctld`-compatible TCP bridge (`127.0.0.1:4532`) with live UI toggle for external apps (Nexus, OpenHamClock, QLog, WSJT-X).
* **Hardware-Agnostic YAML Profiles (`/rigs`):** Add support for new radios or receivers by defining declarative YAML command maps—no core Python recompilation required.
* **60 FPS Panadapter & Smart Waterfall:** Real-time RF spectrum analyzer and scrolling waterfall (`50 kHz` to `2.00 MHz` span) plus a `0–3500 Hz` USB audio passband waterfall featuring one-click **🎯 Clear Slot** TX placement, `300–3000 Hz` passband curtains, 15-second UTC cycle gridlines, and decoded callsign overlays.
* **Live POTA & SOTA Spot Pins (`plugins/pota_sota_spots.py`):** Streams live Parks on the Air and Summits on the Air spots onto the event bus and pins clickable callsign tags across the RF panadapter.
* **Built-In Hardware Safety & TX Guardrails:** Automatic PTT unkey failsafe on WebSocket disconnect, US amateur band-edge TX guardrails (`dial + audio offset`), automatic ALC drive trim, `if_output` SDR front-end protection notices, and automatic SDR blanking during transmit.
* **USB Audio & TX Telemetry:** Detects transceiver USB audio codecs automatically and switches meter bars between RX S-Meter (`dBm`) and TX Power/ALC/SWR.
* **Modular Custom Faceplate Builder (`ui/custom.html`):** Click-and-swap rack builder with selectable deck layouts (*Classic 70/30*, *3-Column Rack*, *Eyebrow + 3-Bay*, *Contest 60/40*), chassis finishes (*Dark Rack*, *Brushed Steel*, *Vintage Bakelite*), programmable Macro Banks, JSON preset export/import with auto-backup snapshots, and built-in presets including *Ol' Geezer's Radio* and *Modern Contest & DX Rack*.

### Modular Custom Faceplate Builder (`ui/custom.html`)
![Ol' Geezer's Radio Custom Faceplate](docs/images/ol-geezers-radio.png)
*The vintage **Ol' Geezer's Radio** rack preset in `ui/custom.html` — featuring an 11-band illuminated slide-rule dial, 8-digit Nixie VFO, backlit analog sector meter, weighted flywheel, 3D chrome bat-handle toggles, click-and-swap module slots, and a built-in `RIGCTLD :4532` bridge toggle.*

## Native Two-Way Digital & CW (v0.9.1-beta)
* **Forward-Looking FT8 Cockpit (`ui/rack-plugins.js`):** Parsed **FT8 Target Cards** with green `CQ`, blue `CQ POTA/SOTA`, and gold `REPLY` badges, audio Hz pitch pills, live **Active QSO** transcript, automatic odd/even UTC slot parity, fine `0.2%–15%` USB audio `Drive` control, and a 1-click **Work** 4-step Auto-Sequencer.
* **Native RX/TX Engines:** FT8, FT4, WSPR, 4ms Goertzel CW, Squaring-AFC BPSK31, and ATC RTTY.
* **Direct QLog UDP & Local ADIF Backup (`plugins/qlog_logger.py`):** Automatically logs completed QSOs in ADIF 3.1.4 via UDP (`127.0.0.1:9876`) to QLog while saving a local backup log on disk.

## Digital Modes & Modularity
WaveDeck OS keeps its core lightweight and self-contained by separating **embedded decoders** from **optional companion app bridges**:

* **Built-In / Headless Decoders (No External GUI Required):**
  * **CW (Morse):** Native Python audio DSP decoder (`plugins/cw_decoder.py`) aligned to your RX audio cursor.
  * **FT8:** Standalone headless decoder (`plugins/ft8_decoder.py`) driven by `/usr/bin/jt9` on 15-second UTC boundaries, plotting staggered callsign tags across both waterfalls.
  * **PSK31 / RTTY:** Native two-way RX/TX DSP engines in `/plugins` with automatic USB Audio CODEC routing and per-mode `Drive` ALC memory.
* **Optional Companion Bridges (`/plugins`):**
  * **JS8Call (`plugins/js8_spots.py`):** JS8Call is not embedded in WaveDeck OS because it does not ship a standalone CLI modem binary. Instead, when JS8Call is running alongside WaveDeck OS (`127.0.0.1:4532` CAT + TCP `2442` API), WaveDeck automatically mirrors JS8 spots onto your waterfalls, displays incoming messages, and provides an in-cockpit JS8 launch & TX message bar.
  * **WSJT-X (`plugins/wsjtx_spots.py`):** Optional UDP spot bridge if you run external WSJT-X for FT8/FT4 transmitting.

## Supported Radio Profiles (`/rigs`)
WaveDeck OS ships with **4 master wire-protocol bases** (`rigs/base/`) and **21 transceiver profiles** built directly from official manufacturer CAT reference manuals (`verified on hardware` marked where bench-tested):

| Manufacturer | Supported Models | Protocol Base | Notes |
| :--- | :--- | :--- | :--- |
| **Yaesu** | **FTdx10** *(Hardware-Verified)*, **FT-710**, **FTdx101D**, **FTdx101MP**, **FTX-1 Field**, **FTX-1 Optima** | `base/yaesu_ascii_9digit.yaml` | 9-digit ASCII CAT (`38400` baud, HF–70cm dual-RX & 10W/100W on FTX-1) |
| **Yaesu** | **FT-991A**, **FT-891** | `base/yaesu_ascii_8digit.yaml` | 8-digit ASCII CAT (`38400` baud, HF–70cm on FT-991A) |
| **Icom** | **IC-7300** (`0x94`), **IC-705** (`0xA4`), **IC-7610** (`0x98`), **IC-9700** (`0xA2`), **IC-7100** (`0x88`), **IC-7000** (`0x70`) | `base/icom_civ_standard.yaml` | Native binary CI-V hex with automatic `{civ}` address expansion |
| **Kenwood** | **TS-890S**, **TS-590SG** | `base/kenwood_ascii_11digit.yaml` | 11-digit ASCII CAT (`115200` baud) |
| **Elecraft** | **K4**, **K3S** | `base/kenwood_ascii_11digit.yaml` | 11-digit ASCII CAT with Elecraft `MD` mode mapping |
| **Xiegu** | **G90**, **X6100**, **X6200** | `base/icom_civ_standard.yaml` | Native binary CI-V hex (`19200` baud, address `0x70`) |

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
* **Windows 10/11 *(Hardware-Verified)*:** Double-click `launchers\start_wavedeck_silent.vbs` to launch the daemon silently and open the cockpit in your default browser.

### Windows 10 / 11 Setup Guide

![WaveDeck OS FT8 Cockpit on Windows 11](docs/images/win11-ft8-cockpit.png)

*WaveDeck OS running natively on Windows 11 with Yaesu FTdx10 CAT, USB Audio CODEC, and live FT8 decoding.*

1. **Install Prerequisites (`winget`):**
   Windows 11 does not ship with Python or Git pre-installed. Open **PowerShell** and run:
   ```powershell
   winget install -e --id Python.Python.3.12
   winget install -e --id Git.Git
   winget install -e --id JoeTaylor.WSJT-X
   ```
   *(WSJT-X provides `jt9.exe` and `wsprd.exe` in `C:\WSJT\wsjtx\bin\` for native FT8/FT4/WSPR decoding. **Close and reopen PowerShell** after installing so Windows reloads your `PATH`.)*

2. **Clone & Create Virtual Environment:**
   ```powershell
   git clone https://github.com
   cd wavedeck-os
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser -Force
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. **Transceiver COM Port Safety (FTdx10 / Dual-UART Radios):**
   - In Windows **Device Manager** (or `Get-CimInstance Win32_SerialPort`), always select the **Enhanced COM Port** for CAT control.
   - **Never** select the **Standard COM Port**?it is wired to hardware DTR/RTS PTT/CW keying lines and can key your transmitter when opened.

4. **Dual-Boot Linux / Windows Clock Sync (Required for FT8/FT4):**
   - Linux stores UTC in the motherboard hardware clock while Windows defaults to Local Time, causing a multi-hour offset and clock drift that breaks FT8's ?1.5s sync window.
   - Run in an **Administrator PowerShell** to lock Windows to UTC and force an NTP time sync:
     ```powershell
     reg add "HKLM\SYSTEM\CurrentControlSet\Control\TimeZoneInformation" /v RealTimeIsUniversal /t REG_DWORD /d 1 /f
     Set-Service w32time -StartupType Automatic
     Start-Service w32time
     w32tm /resync /force
     ```

5. **Launch & Stop:**
   - Start daemon, plugins, and cockpit browser tab: `.\launchers\start_wavedeck.bat` (or double-click `launchers\start_wavedeck_silent.vbs`).
   - Stop all background WaveDeck processes: `.\launchers\stop_wavedeck.bat`.

## Contributing a Radio Profile
Adding a new transceiver takes ~15 lines of YAML and **zero Python changes**. Point `extends:` to one of the 4 master protocol templates in `rigs/base/` and override only your rig's identity, CI-V hex address (`{civ}`), baud rate, and power/band limits:

```yaml
extends: "base/icom_civ_standard.yaml"

meta:
  manufacturer: Icom
  model: IC-705
  id: icom-ic705
  category: transceiver
  author: WaveDeck OS Core
  tested_on_hardware: false

transport:
  civ_address: "A4"

capabilities:
  freq_max_hz: 470000000
  max_power_watts: 10
```

See `docs/RIG_PROFILE_SPEC.md` or open a **[Rig Profile Issue](../../issues/new/choose)** to submit a profile or report live hardware test results.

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
| **Native PSK31 / RTTY** | `DATA-U` | `1000–2500 Hz` (right-click trace) | Squaring AFC tracks ±30 Hz; adjust `Drive` slider for 0–2 ALC |

### Synthetic Decoder Verification (`scripts/test_decoders.py`)
Run `python3 scripts/test_decoders.py` anytime (no radio required) to verify CW, BPSK31, and RTTY DSP decoding against synthetic noisy/offset test signals.

## Supported Transceivers & CAT Architecture

WaveDeck OS uses a **zero-Hamlib, declarative YAML rig profile engine**. Instead of relying on external daemon wrappers (`rigctld`/`flrig`) or hardcoded C backends, transceivers inherit from **4 master CAT protocol bases** and override only their model-specific differences.

### 4 Master CAT Protocol Bases

1. **Yaesu Extended ASCII (`yaesu_ascii`)** — Modern semicolon-terminated ASCII commands (`FA;`, `MD0;`, `TX;`) with S-meter, power, SWR, and VFO A/B control.
2. **Kenwood / Elecraft / Xiegu ASCII (`kenwood_ascii`)** — Semicolon-terminated Kenwood-style ASCII commands (`FA;`, `MD;`, `TX;`, `RX;`) adapted for Kenwood, Elecraft, and Xiegu framing variations.
3. **Icom CI-V Binary (`icom_civ`)** — Framed binary protocol (`FE FE <to> <from> <cmd> ... FD`) supporting BCD frequency encoding, mode bytes, and configurable CI-V hex addresses.
4. **Yaesu Legacy 5-Byte Binary (`yaesu_ft8x7`)** — Fixed 5-byte BCD/opcode packets used by classic FT-817/857/897 series transceivers.

### Transceiver Compatibility Matrix (21 Radios)

| Manufacturer | Model | Profile File | Protocol Base | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Elecraft** | K3S | `rigs/elecraft_k3s.yaml` | `kenwood_ascii` | Supported |
| **Elecraft** | K4 | `rigs/elecraft_k4.yaml` | `kenwood_ascii` | Supported |
| **Yaesu** | FT-710 | `rigs/ft710.yaml` | `yaesu_ascii` | Supported |
| **Yaesu** | FT-891 | `rigs/ft891.yaml` | `yaesu_ascii` | Supported |
| **Yaesu** | FT-991A | `rigs/ft991a.yaml` | `yaesu_ascii` | Supported |
| **Yaesu** | FTdx10 | `rigs/ftdx10.yaml` | `yaesu_ascii` | Verified Hardware |
| **Yaesu** | FTdx101D | `rigs/ftdx101d.yaml` | `yaesu_ascii` | Supported |
| **Yaesu** | FTdx101MP | `rigs/ftdx101mp.yaml` | `yaesu_ascii` | Supported |
| **Yaesu** | FTX-1 Field | `rigs/ftx1_field.yaml` | `yaesu_ascii` | Supported |
| **Yaesu** | FTX-1 Optima | `rigs/ftx1_optima.yaml` | `yaesu_ascii` | Supported |
| **Xiegu** | G90 | `rigs/g90.yaml` | `icom_civ` | Supported |
| **Icom** | IC-7000 | `rigs/ic7000.yaml` | `icom_civ` | Supported |
| **Icom** | IC-705 | `rigs/ic705.yaml` | `icom_civ` | Supported |
| **Icom** | IC-7100 | `rigs/ic7100.yaml` | `icom_civ` | Supported |
| **Icom** | IC-7300 | `rigs/ic7300.yaml` | `icom_civ` | Supported |
| **Icom** | IC-7610 | `rigs/ic7610.yaml` | `icom_civ` | Supported |
| **Icom** | IC-9700 | `rigs/ic9700.yaml` | `icom_civ` | Supported |
| **Kenwood** | TS-590SG | `rigs/ts590sg.yaml` | `kenwood_ascii` | Supported |
| **Kenwood** | TS-890S | `rigs/ts890s.yaml` | `kenwood_ascii` | Supported |
| **Xiegu** | X6100 | `rigs/xiegu_x6100.yaml` | `icom_civ` | Supported |
| **Xiegu** | X6200 | `rigs/xiegu_x6200.yaml` | `icom_civ` | Supported |

### Adding a New Radio with `extends:` (Contributor Guide)

You do not need to write Python to add support for a new transceiver. Create a new file in `rigs/<model>.yaml` and inherit from an existing profile or one of the 4 master protocol bases using `extends:`:

```yaml
# Example: rigs/ft710.yaml
extends: ftdx10.yaml

meta:
  manufacturer: Yaesu
  model: FT-710
  description: "Yaesu FT-710 HF/50MHz SDR Transceiver"

serial:
  baudrate: 38400

# Override only the commands or mode mappings that differ from the base profile
modes:
  DATA-U: "MD0C;"
  DATA-L: "MD08;"
```

For CI-V radios, specify your transceiver's default hex address under `civ:`:

```yaml
# Example: rigs/ic705.yaml
extends: ic7300.yaml

meta:
  manufacturer: Icom
  model: IC-705

civ:
  rig_address: 0xA4
  controller_address: 0xE0
```

See `docs/RIG_PROFILE_SPEC.md` for the full schema reference.

## 💻 Hardware Requirements

WaveDeck OS separates the **headless daemon** (`wavedeckd.py`) from the **browser cockpit** (`ui/index.html`). You can run both on a single shack workstation, or run the daemon on a tiny low-power box next to your radio and open the UI from any laptop, tablet, or phone on your network.

| Role | Minimum Hardware | Recommended |
| :--- | :--- | :--- |
| **Headless Shack Host** *(CAT + SDR IQ + Decoders)* | Raspberry Pi 4 (4 GB RAM) or Celeron N5105, 32 GB storage, 2× USB 3.0 | Intel N100 mini-PC (8 GB RAM), 128 GB SSD, 1 Gbps Ethernet |
| **Single-Box Workstation** *(Host + High-FPS Browser UI)* | Quad-core x86_64 CPU, 8 GB RAM, integrated GPU with WebGL2 | Modern multi-core CPU, 16 GB RAM, dedicated GPU (for 60 FPS high-res waterfall) |
| **Remote Browser Client** *(UI Only)* | Any modern browser (Chrome, Firefox, Edge, Safari) on laptop, tablet, or phone | Desktop/laptop with hardware-accelerated WebGL2 |

---

## 🌐 Remote Access & Security

Because WaveDeck OS communicates over a lightweight WebSocket bus and renders in a standard web browser, remote operation works out of the box—no proprietary hardware boxes (like an SCU-LAN10) or legacy audio bridges required.

1. **Home LAN / Porch Operation:**
   * Configure the daemon host to bind to `0.0.0.0` (instead of `127.0.0.1`) and open port `8765` on your shack host's firewall.
   * Point any browser on your local network to `http://<shack-host-ip>:8765`.
2. **Remote Over the Internet (Recommended: Mesh VPN):**
   * Install [Tailscale](https://tailscale.com) or [WireGuard](https://wireguard.com) on both your shack host and your remote device.
   * Connect directly to your shack's private VPN IP (`http://100.x.y.z:8765`). This avoids exposing transmitter controls to the public internet or configuring router port forwarding.
3. **Important Security Note:**
   * Never expose an unauthenticated WaveDeck OS port (`8765`) directly to the public internet without a VPN or an HTTPS/WSS reverse proxy with authentication.

📖 For step-by-step firewall rules, Tailscale VPN setup, and HTTPS voice notes, see **[docs/REMOTE_SETUP.md](docs/REMOTE_SETUP.md)**.

### 🔌 DIY ESP32-S3 + ES8388 Accessory Interface Card
Need a single-cable USB interface for legacy transceivers or isolated rig control? Build our open-source hardware adapter:
* **Hardware BOM & Schematic Guide:** [`hardware/`](hardware/)
* **Breadboard & Wiring Guide:** [`docs/`](docs/)
* **ESP32-S3 PlatformIO Firmware:** [`firmware/`](firmware/)
