---
name: Contribute a Radio or SDR Profile
about: Submit a new YAML hardware profile or diagnostic CAT trace for WaveDeck OS
title: "[Rig Profile] Manufacturer Model (e.g., Icom IC-7300)"
labels: rig-profile, help wanted
---

## Hardware Details
* **Manufacturer & Model:** 
* **Category:** Transceiver / SDR Receiver
* **Default Connection:** Serial / USB / Network (e.g., `/dev/ttyUSB0` @ `38400` or `115200` baud)
* **Dedicated Rear IF-OUT Port (`if_output`):** `true` / `false`
* **USB Audio Device Name (`arecord -l`):** (e.g., `USB AUDIO  CODEC`)

## YAML Profile or CAT Trace
Paste your proposed `/rigs/<model>.yaml` file below, or attach a diagnostic trace captured via:
```bash
python3 core/wavedeckd.py --rig rigs/ftdx10.yaml --trace cat_trace.log
```
