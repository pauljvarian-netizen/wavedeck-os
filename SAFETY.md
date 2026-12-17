# WaveDeck OS — Hardware & RF Safety Policy

WaveDeck OS controls physical radio transceivers and sensitive Software Defined Radio (SDR) receivers. Always verify your frequency, operating mode, power output, and antenna routing before transmitting.

## 1. SDR Front-End Protection
SDR receivers (such as SDRplay RSP1B, RTL-SDR, and Airspy) have sensitive front-end amplifiers that can be permanently damaged by transmit RF power.

* **Transceivers Without Native IF Output (`if_output: false`, e.g., Yaesu FTdx10, FT-710):**
  * Never connect an SDR directly to an active transmit antenna line without a dedicated **RF T/R switch**, **PIN-diode limiter**, or an internal **RX-only panadapter tap** (such as a RadioSPECTRAL FTRX-10) installed according to the manufacturer's instructions.
  * When a rig profile declares `if_output: false`, WaveDeck OS displays an active safety notice and emits a `rig.tx_pre` event on the WebSocket bus prior to keying transmit.
* **Transceivers With Native IF Output (`if_output: true`, e.g., FTdx101D/MP, FTdx3000):**
  * Connect the SDR strictly to the low-level rear-panel **IF OUT** jack, never to an antenna port.

## 2. Transmit Watchdog Failsafe
* `wavedeckd` maintains an active heartbeat with connected control clients. If a browser tab closes, crashes, or loses network connectivity while the transceiver is keyed (`tx: true`), the daemon immediately issues the rig's `ptt_off` CAT command to unkey the transmitter.

## 3. Diagnostic Log Privacy
* Before uploading diagnostic CAT traces to GitHub issues, ensure no personal callbook credentials or private network details are included.
