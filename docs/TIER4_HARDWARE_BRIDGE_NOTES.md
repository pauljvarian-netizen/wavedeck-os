# WaveDeck OS — Tier 4 External Hardware Bridge Notes (Out-of-Core)

## 1. Yaesu 13-Pin ACC Scope Bridge (ESP32-S3 / Raspberry Pi)
Transceivers such as the **Yaesu FTdx10**, **FTdx101D**, and **FTdx101MP** output internal panadapter/scope data on the rear **13-pin DIN `ACC`** connector (used by the Yaesu SCU-LAN10).
* **Zero T/R Switching Required:** Because the scope feed comes from the digital ACC port rather than an antenna RF tap, there is zero risk of front-end overload during TX.
* **Pin 8 Voltage Warning:** Pin 8 on the 13-pin ACC jack carries **+13.8V DC**. Keep Pin 8 isolated from 3.3V ESP32-S3 / Raspberry Pi GPIO pins and power the microcontroller via host USB.

## 2. Integration via Frozen WebSocket Bus (`v1.0` @ `ws://127.0.0.1:8765`)
To keep `core/wavedeckd.py` hardware-agnostic, external microcontroller bridges remain strictly out-of-core and stream normalized spectrum frames matching WaveDeck OS's `v1.0` binary header:
* **Header (`<dI`, 12 bytes):** `Float64 center_hz` + `Uint32 span_hz`
* **Payload (`Float32[]`):** `N` signal bins normalized to `-130.0 .. -20.0 dBFS`

## 3. Vintage / Analog Transceiver Bridge (Pi / NUC)
The same external bridge pattern can interface legacy non-CAT transceivers to WaveDeck OS by translating hardware PTT relays, VFO encoder/counter pulses, and USB audio into standard `v1.0` WebSocket events (`rig.state`, `PTT`, `SET_FREQ`).
