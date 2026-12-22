# WaveDeck OS — Accessory Interface Card Breadboard BOM

Breadboard-ready bill of materials for prototyping the **ESP32-S3 + ES8388** universal radio accessory bridge (USB Audio + USB CDC Serial / CAT + isolated PTT/SQL).

## 1. Core Active Modules (Breakout Boards)

| Qty | Component | Exact Spec / Search Term | Approx. Price | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| 1–2 | **ESP32-S3 DevKitC-1** | `ESP32-S3-DevKitC-1 N16R8` (dual USB-C ports: `USB` native OTG + `UART`) | $8–$12 | Main MCU; enumerates as composite USB Audio + USB Serial to WaveDeck OS |
| 1–2 | **ES8388 Audio Codec Breakout** | `ES8388 Stereo Audio Codec Module` (I2S + I2C pins broken out to 0.1" headers) | $6–$10 | 24-bit 48 kHz stereo ADC/DAC for clean RX/TX radio audio |
| 1 | **Logic Level Shifter (4-Ch)** | `BSS138 4-Channel I2C/UART Bidirectional Logic Level Converter` (3.3V <-> 5V) | $2–$4 | Adapts 3.3V ESP32-S3 UART to 5V TTL CI-V / CAT radio ports |

## 2. Isolation & Keying Components (Through-Hole DIP)

| Qty | Component | Exact Spec / Part Number | Approx. Price | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| 2–4 | **600Ω:600Ω Audio Isolation Transformers** | **Bourns `LM-NP-1001-B1L`** or **Triad `TY-145P`** | $3–$5 ea | Galvanically isolates RX and TX audio between radio and PC |
| 2 | **LTV-827 Dual Optocoupler** | **Lite-On `LTV-827`** (DIP-8 through-hole) | $0.60 ea | Isolated PTT keying (Ch 1) and Squelch/COS sense or CW keying (Ch 2) |
| 2 | **1N4148 Switching Diodes** | Standard through-hole `1N4148` | $0.10 ea | Reverse-voltage protection across optocoupler outputs |

## 3. Passives & Trimmers (Through-Hole)

| Qty | Component | Value / Spec | Purpose |
| :--- | :--- | :--- | :--- |
| 1 | **Resistors Assortment Kit** | `1/4W 1% Metal Film` (`330Ω`, `1kΩ`, `4.7kΩ`, `10kΩ`) | Optocoupler LED current limiting (`330Ω`), I2C pull-ups (`4.7kΩ`), audio attenuation pads |
| 2 | **Multi-Turn Trimmer Pots** | `10kΩ` 3296W through-hole trimpots | Fine-tuning TX drive level into the radio's MIC/DATA port so ALC stays at zero |
| 4 | **Non-Polarized Coupling Capacitors** | `1µF` or `10µF` 50V ceramic/film capacitors | DC-blocking on RX/TX audio transformer windings |

## 4. Connectors & Breadboard Prototyping Supplies

| Qty | Component | Exact Spec | Purpose |
| :--- | :--- | :--- | :--- |
| 1 | **830-Point Solderless Breadboard + Jumper Kit** | Full-size breadboard + M-M & M-F DuPont jumpers | Solder-free circuit assembly |
| 2 | **USB-C Data Cables** | USB-A to USB-C or USB-C to USB-C **data** cables (not charge-only) | Connects ESP32-S3 native `USB` port to Linux/Windows PC |
| 2 | **3.5mm TRS Breakout Jacks** | `PJ-320A` or screw-terminal 3.5mm TRS stereo breakout boards | Plugs into CI-V / CAT jacks and standard 3.5mm audio patch cables |
| 1–2 | **6-Pin Mini-DIN Pigtail Cable** | `6-Pin Mini-DIN Male-to-Male Data Cable` (cut in half) | Connects to standard 6-pin Mini-DIN DATA/packet ports on Yaesu, Icom, and Kenwood rigs |
| 1 | **8-Pin DIN / RJ-45 Breakout (Optional)** | Screw-terminal 8-pin DIN or RJ-45 breakout adapter | Adapts legacy ACC ports without soldering |

## Buying Verification Checklist
- [ ] Confirm MCU is specifically **ESP32-S3** (not original ESP32 or ESP32-C3) so hardware **USB-OTG** is present.
- [ ] Confirm dev board has **two USB-C ports** (`USB` + `UART`) for simultaneous flashing/serial debug and USB Audio testing.
