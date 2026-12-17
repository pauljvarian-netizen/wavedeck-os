# WaveDeck OS — Universal Rig Profile Specification (v0.1)

Every transceiver or receiver supported by WaveDeck OS is defined by a single declarative YAML file in `/rigs`. The core daemon (`wavedeckd`) reads these definitions to translate normalized WebSocket intents (`SET_FREQ`, `SET_MODE`, `PTT`) into manufacturer-specific wire commands without hardcoding radio logic.

## Required Top-Level Sections

1. **`meta`**: Manufacturer, model name, device class (`transceiver` or `receiver`), and contributor credit.
2. **`transport`**: Connection type (`serial`, `network`, or `usb_sdr`), default baud rate, framing (`8N1`), and command terminator (e.g., `;` for Yaesu/Kenwood).
3. **`capabilities`**: Frequency coverage limits, supported modes, dual-VFO support, and **hardware safety flags** (such as `if_output: false` for SDR front-end protection).
4. **`commands`**:
   * `read`: Poll commands and regex/slice parsers to extract live state (`freq_hz`, `mode`, `s_meter`, `tx`).
   * `write`: Format strings using `{freq_hz}`, `{freq_padded}`, or `{mode_code}` placeholders to send commands to the hardware.
5. **`modes`**: Bidirectional mapping between WaveDeck normalized mode names (`USB`, `LSB`, `CW-U`, `DATA-U`, `FM`, `AM`) and the radio's native CAT codes.
