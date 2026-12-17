# WaveDeck OS — Universal Rig Profile Specification (v0.2)

Every transceiver or receiver supported by WaveDeck OS is defined by a declarative YAML file in `/rigs`. The core daemon (`wavedeckd.py`) translates normalized WebSocket intents (`SET_FREQ`, `SET_MODE`, `PTT`, `RIG_ACTION`) into manufacturer-specific wire commands without hardcoding radio logic.

## Required Top-Level Sections

1. **`meta`**: Manufacturer, model name, `id`, `category` (`transceiver` or `receiver`), `author`, and `tested_on_hardware` (`true|false`).
2. **`transport`**:
   * `type`: `serial` (with `default_port`, `baud_rate`, `data_bits`, `parity`, `stop_bits`, `timeout_ms`).
   * `framing`: `ascii` (default, semicolon-terminated `;`) or `civ_hex` (binary Icom/Xiegu CI-V hex packets terminated with `FD`, plus `civ_address`).
3. **`capabilities`**: `freq_min_hz`, `freq_max_hz`, power limits, `dual_vfo`, and **hardware safety flags** (`if_output: true|false` for SDR front-end protection).
4. **`modes`**: Bidirectional mapping between WaveDeck normalized mode names (`LSB`, `USB`, `CW-U`, `CW-L`, `DATA-U`, `DATA-L`, `FM`, `AM`, `RTTY-U`, `RTTY-L`) and native CAT/CI-V codes.
5. **`commands`**:
   * `read`: Poll commands (`send`), regex extractors (`match`), and optional flags (`bcd_freq: true` for 5-byte little-endian CI-V BCD frequency; `bcd_val: true` for 2-byte CI-V BCD meters/levels).
   * `write`: Format strings using `{freq_hz}`, `{freq_bcd}`, `{mode_code}`, `{watts}`, or `{val}` placeholders.
