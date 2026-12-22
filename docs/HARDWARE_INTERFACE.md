# WaveDeck OS — Accessory Interface Card Schematic & Breadboard Wiring Guide

Hardware reference for the **ESP32-S3 + ES8388** universal transceiver accessory interface card. Connects any non-USB radio (6-pin Mini-DIN DATA, Icom CI-V, Yaesu/Kenwood TTL CAT, or ACC jack) to **WaveDeck OS** over a single USB-C cable (**48 kHz USB Audio Class + USB CDC Serial**).

---

## 1. System Block Diagram

```text
+-------------------+   USB-C (Composite UAC Audio + CDC Serial)   +--------------------+

|   WaveDeck OS     | <==========================================> |  ESP32-S3 DevKitC  |
| (Linux / Windows) |                                              |  (Native USB-OTG)  |
+-------------------+                                              +--------------------+

                                                                      |      |       |
                                                          I2S + I2C --+      |       +-- UART1 (3.3V)

                                                              |              |              |
                                                              v              v              v
                                                       +------------+  +-----------+  +------------+

                                                       |   ES8388   |  |  LTV-827  |  |  BSS138    |
                                                       | 48kHz ADC/ |  | Dual Opto |  | 3.3V<->5V  |
                                                       |    DAC     |  | PTT / SQL |  | Level Shift|
                                                       +------------+  +-----------+  +------------+

                                                         |        |       |      |          |
                                                      RX In    TX Out  PTT Out SQL In  5V CI-V / CAT

                                                         |        |       |      |          |
                                                       [600Ω]   [600Ω]    |      |          |
                                                       Xfmr 1   Xfmr 2    |      |          |

                                                         |        |       |      |          |
                                                      ===+========+=======+======+==========+===
                                                      6-Pin Mini-DIN DATA  &  3.5mm TRS CI-V/CAT
```

---

## 2. ESP32-S3 GPIO Pinout Table

*All pins below avoid ESP32-S3 strapping pins (`GPIO 0, 3, 45, 46`) and octal PSRAM pins (`GPIO 33–37` on N16R8 modules) so boot and PSRAM remain 100% reliable.*

| ESP32-S3 Pin | Net Name | Target Module Pin | Signal Direction | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **`3V3`** | `VCC_3V3` | ES8388 `3.3V`, BSS138 `LV` | Power Out | Logic & codec power rail |
| **`5V` (VBUS)** | `VCC_5V` | BSS138 `HV` | Power Out | High-side reference for 5V TTL CI-V / CAT |
| **`GND`** | `DGND` | ES8388 `GND`, BSS138 `GND`, LTV-827 Pins 2 & 5 | Ground | PC/Digital ground (isolated from RF/Radio audio ground) |
| **`GPIO 8`** | `I2C_SDA` | ES8388 `SDA` | Bidirectional | Codec control bus (`4.7kΩ` pull-up to `3V3` if not on breakout) |
| **`GPIO 9`** | `I2C_SCL` | ES8388 `SCL` | Output | Codec control clock (`4.7kΩ` pull-up to `3V3` if not on breakout) |
| **`GPIO 4`** | `I2S_MCLK` | ES8388 `MCLK` | Output | Master clock (`12.288 MHz` = `256 × 48 kHz`) |
| **`GPIO 5`** | `I2S_BCLK` | ES8388 `SCLK` | Output | I2S bit clock (`3.072 MHz`) |
| **`GPIO 6`** | `I2S_WS` | ES8388 `LRCK` | Output | I2S Left/Right word select (`48.000 kHz`) |
| **`GPIO 7`** | `I2S_DOUT` | ES8388 `DSDIN` | Output | TX audio stream (PC -> ES8388 DAC -> Radio) |
| **`GPIO 15`** | `I2S_DIN` | ES8388 `ASDOUT` | Input | RX audio stream (Radio -> ES8388 ADC -> PC) |
| **`GPIO 16`** | `PTT_OUT` | LTV-827 Pin 1 (via `330Ω`) | Output | Active-HIGH keys transceiver PTT via Opto Ch 1 |
| **`GPIO 17`** | `SQL_IN` | LTV-827 Pin 6 | Input (`PULLUP`) | Active-LOW squelch / COS detect from Opto Ch 2 |
| **`GPIO 18`** | `CAT_TX` | BSS138 `LV1` | Output | UART1 TX (`3.3V`) -> shifted to `HV1` (`5V`) |
| **`GPIO 21`** | `CAT_RX` | BSS138 `LV2` | Input | UART1 RX (`3.3V`) <- shifted from `HV2` (`5V`) |
| **`GPIO 19 / 20`** | `USB_D-` / `USB_D+` | Native `USB` Port | Bidirectional | Hardware USB-OTG (do not wire to breadboard) |

---

## 3. Breadboard Sub-Circuit Wiring

### A. Galvanic Audio Isolation (RX & TX Transformers)
Keep **Radio Ground (`RADIO_GND`)** completely separate from **ESP32 Digital Ground (`DGND`)** across the two `600Ω:600Ω` transformers (`Bourns LM-NP-1001-B1L` or `Triad TY-145P`) to eliminate ground-loop hum and RF feedback.

* **RX Audio Path (Transceiver -> ES8388 Line-In):**
  1. Mini-DIN **Pin 5** (`DATA OUT 1200 bps`) -> `10µF` non-polarized capacitor -> **Transformer 1 Pin 1** (Primary +)
  2. Mini-DIN **Pin 2** (`RADIO_GND`) -> **Transformer 1 Pin 2** (Primary -)
  3. **Transformer 1 Pin 3** (Secondary +) -> ES8388 **`LIN1`** (Left Line Input)
  4. **Transformer 1 Pin 4** (Secondary -) -> ES8388 **`AGND` / `GND`**

* **TX Audio Path (ES8388 Line-Out -> Transceiver):**
  1. ES8388 **`LOUT1`** -> `10µF` non-polarized capacitor -> **`10kΩ` Trimmer Pot Pin 1** (top)
  2. ES8388 **`AGND` / `GND`** -> **`10kΩ` Trimmer Pot Pin 3** (bottom) and **Transformer 2 Pin 2** (Primary -)
  3. **`10kΩ` Trimmer Pot Pin 2** (wiper) -> **Transformer 2 Pin 1** (Primary +)
  4. **Transformer 2 Pin 3** (Secondary +) -> Mini-DIN **Pin 1** (`DATA IN`)
  5. **Transformer 2 Pin 4** (Secondary -) -> Mini-DIN **Pin 2** (`RADIO_GND`)

*(Calibration note: Start with the `10kΩ` TX trimmer at ~25% rotation, transmit a test tone in WaveDeck OS, and slowly turn up until the radio shows target RF power with **zero ALC deflection**.)*

---

### B. Opto-Isolated PTT & Squelch (`LTV-827` DIP-8)

```text
          LTV-827 (Top View)
        +--------------------+
  PTT ->| 1 (A1)      (C1) 8 |-> Radio PTT (Mini-DIN Pin 3)
 DGND ->| 2 (K1)      (E1) 7 |-> RADIO_GND (Mini-DIN Pin 2)
  SQL ->| 3 (A2)      (C2) 6 |-> ESP32 GPIO 17 (INPUT_PULLUP)
RGND ->| 4 (K2)      (E2) 5 |-> DGND
        +--------------------+
```

* **Channel 1 (PTT Keying):**
  * **Pin 1:** ESP32 `GPIO 16` -> `330Ω` resistor -> LTV-827 Pin 1
  * **Pin 2:** ESP32 `DGND`
  * **Pin 8:** Mini-DIN **Pin 3** (`PTT`) + `1N4148` diode cathode (band)
  * **Pin 7:** Mini-DIN **Pin 2** (`RADIO_GND`) + `1N4148` diode anode
* **Channel 2 (Squelch / COS Sense — Optional):**
  * **Pin 3:** Mini-DIN **Pin 6** (`SQL`) -> `1kΩ` resistor -> LTV-827 Pin 3
  * **Pin 4:** Mini-DIN **Pin 2** (`RADIO_GND`)
  * **Pin 6:** ESP32 `GPIO 17` (`SQL_IN`)
  * **Pin 5:** ESP32 `DGND`

---

### C. TTL CI-V / CAT Level Shifter (`BSS138`)
* **Power rails:** `LV` = ESP32 `3V3` | `HV` = ESP32 `5V` | `GND` = `DGND` *(Note: Direct TTL CI-V/CAT requires connecting `DGND` to the CI-V sleeve ground; for full CAT isolation, add a second `LTV-827` on `CAT_TX`/`CAT_RX`).*
* **Mode 1 — Icom CI-V (Single-Wire 3.5mm TS/TRS Jack):**
  * Wire `HV1` (`CAT_TX`) -> `1N4148` diode (cathode/band toward `HV1`) -> **3.5mm Tip**
  * Wire `HV2` (`CAT_RX`) -> **3.5mm Tip**
  * Add a `4.7kΩ` pull-up resistor from **3.5mm Tip** to `5V` (`HV`)
  * Wire **3.5mm Sleeve** -> `GND`
* **Mode 2 — Yaesu / Kenwood Split TTL UART:**
  * `HV1` (`CAT_TX`) -> Radio `RXD`
  * `HV2` (`CAT_RX`) -> Radio `TXD`
  * `GND` -> Radio `GND`

---

## 4. Standard 6-Pin Mini-DIN DATA Connector Pinout

Used by Yaesu (`FT-817/857/897/450/991A`), Icom (`IC-706/7000/7100/9100`), and Kenwood (`TS-480/570/2000`):

| Mini-DIN Pin | Standard Signal | Interface Card Connection |
| :--- | :--- | :--- |
| **1** | `DATA IN` (TX Audio) | Transformer 2 Secondary (+) |
| **2** | `GND` (`RADIO_GND`) | Transformer 1 Pri (-), Transformer 2 Sec (-), LTV-827 Pins 4 & 7 |
| **3** | `PTT` (Active Low) | LTV-827 Pin 8 (Collector) |
| **4** | `DATA OUT` (9600 bps) | Optional jumper to Transformer 1 Pri (+) for wide discriminator audio |
| **5** | `DATA OUT` (1200 bps) | Default jumper to Transformer 1 Pri (+) for filtered AF audio |
| **6** | `SQL` (Squelch) | LTV-827 Pin 3 (via `1kΩ` resistor) |

---

## 5. Breadboard Smoke-Test Sequence (Before Connecting a Radio)
1. **Power & USB Enumeration:** Plug a USB-C data cable into the ESP32-S3's **`USB`** (native OTG) port and verify Linux/Windows detects both a **USB Audio CODEC (`48 kHz`)** and a **USB Serial (`ttyACM` / `COM`)** port.
2. **I2C Codec Check:** Confirm firmware detects the ES8388 at I2C address `0x10` (or `0x11` depending on `AD0` pin).
3. **PTT Opto Continuity Check:** Put a multimeter in continuity/diode mode across LTV-827 **Pin 8 (+)** and **Pin 7 (-)**. Toggle PTT on via serial (`PTT 1`) and verify resistance drops below `50Ω` (and returns to open-circuit on `PTT 0`).
4. **Audio Loopback Check:** Temporarily jumper Transformer 2 Secondary (+) to Transformer 1 Primary (+) (with a `1kΩ` series resistor), play a `1000 Hz` tone from WaveDeck OS, and verify a clean `1000 Hz` peak on the WaveDeck audio sub-waterfall with zero hum.
