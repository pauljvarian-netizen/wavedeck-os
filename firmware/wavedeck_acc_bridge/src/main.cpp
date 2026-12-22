/**
 * WaveDeck OS — Accessory Interface Card Firmware (ESP32-S3 + ES8388)
 *
 * Exposes a single USB-C connection as:
 *   1. Standard 48 kHz Stereo USB Audio Class (UAC) sound card (RX ADC / TX DAC)
 *   2. USB CDC Serial control & transparent CAT / CI-V bridge
 *
 * Host Serial Commands (115200 baud, newline-terminated):
 *   PING             -> PONG
 *   ID?              -> WAVEDECK-ACC-BRIDGE v1.0
 *   PTT 1 / PTT 0    -> Key / unkey isolated LTV-827 PTT (auto-unkeys after 3s without refresh)
 *   PTT?             -> PTT 1 or PTT 0
 *   SQL?             -> SQL 1 (squelch open / signal) or SQL 0
 *   GAIN <rx> <tx>   -> Set ES8388 PGA RX gain (0-24 dB) and DAC volume (0-100%)
 *   CAT <hex_bytes>  -> Send raw hex bytes out UART1 (CI-V / CAT)
 *   CAT_BAUD <rate>  -> Set UART1 baud rate (default 19200; e.g., 4800, 9600, 38400)
 *   MODE <passthru|cmd> -> Switch USB serial between WaveDeck command mode & raw UART1 passthrough
 */

#include <Arduino.h>
#include <Wire.h>
#include <driver/i2s.h>
#include "USB.h"
#include "USBAudio.h"

// --- GPIO Pinout (matches docs/HARDWARE_INTERFACE.md) ---
static constexpr int PIN_I2C_SDA   = 8;
static constexpr int PIN_I2C_SCL   = 9;
static constexpr int PIN_I2S_MCLK  = 4;
static constexpr int PIN_I2S_BCLK  = 5;
static constexpr int PIN_I2S_WS    = 6;
static constexpr int PIN_I2S_DOUT  = 7;   // ESP32 -> ES8388 DAC (TX Audio)
static constexpr int PIN_I2S_DIN   = 15;  // ES8388 ADC -> ESP32 (RX Audio)
static constexpr int PIN_PTT_OUT   = 16;  // Active-HIGH -> LTV-827 Ch 1
static constexpr int PIN_SQL_IN    = 17;  // Active-LOW  <- LTV-827 Ch 2
static constexpr int PIN_CAT_TX    = 18;  // UART1 TX -> BSS138 -> Radio
static constexpr int PIN_CAT_RX    = 21;  // UART1 RX <- BSS138 <- Radio

static constexpr uint8_t ES8388_ADDR = 0x10; // 0x11 if AD0 pin pulled high
static constexpr uint32_t SAMPLE_RATE = 48000;
static constexpr uint32_t PTT_WATCHDOG_MS = 3000; // Hardware safety timeout

USBAudio usbAudio(SAMPLE_RATE, 2, 16); // 48 kHz, 2-ch stereo, 16-bit PCM
HardwareSerial CatSerial(1);

static bool pttActive = false;
static uint32_t lastPttRefreshMs = 0;
static bool lastSqlState = false;
static bool rawPassthroughMode = false;
static String cmdBuffer;

// --- ES8388 Minimal I2C Register Helpers ---
bool es8388WriteReg(uint8_t reg, uint8_t val) {
    Wire.beginTransmission(ES8388_ADDR);
    Wire.write(reg);
    Wire.write(val);
    return Wire.endTransmission() == 0;
}

bool es8388Init() {
    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, 400000);
    // Reset & power management
    if (!es8388WriteReg(0x00, 0x80)) return false;
    delay(10);
    es8388WriteReg(0x00, 0x05); // Normal mode, VMID 50k
    es8388WriteReg(0x01, 0x40); // Power up analog & reference
    es8388WriteReg(0x02, 0x00); // Power up ADC/DAC/LOUT/LIN
    es8388WriteReg(0x03, 0x00); // Power up ADC L/R & mic bias
    es8388WriteReg(0x04, 0x3C); // Enable LOUT1/ROUT1 (Line Out to radio)
    es8388WriteReg(0x08, 0x00); // Slave mode (ESP32 supplies MCLK/BCLK/WS)

    // ADC setup (RX Audio from LIN1/RIN1 -> I2S 16-bit Philips)
    es8388WriteReg(0x09, 0x00); // 0 dB PGA gain default
    es8388WriteReg(0x0A, 0x00); // LIN1 / RIN1 input select
    es8388WriteReg(0x0C, 0x0C); // I2S 16-bit standard format
    es8388WriteReg(0x0D, 0x02); // MCLK/LRCK = 256 (12.288 MHz / 48 kHz)
    es8388WriteReg(0x10, 0x00); // Left ADC digital volume 0 dB
    es8388WriteReg(0x11, 0x00); // Right ADC digital volume 0 dB

    // DAC setup (TX Audio from I2S -> LOUT1/ROUT1)
    es8388WriteReg(0x17, 0x18); // I2S 16-bit standard format
    es8388WriteReg(0x18, 0x02); // MCLK/LRCK = 256
    es8388WriteReg(0x1A, 0x00); // Left DAC digital volume 0 dB
    es8388WriteReg(0x1B, 0x00); // Right DAC digital volume 0 dB
    es8388WriteReg(0x27, 0xB8); // Left mixer: LDAC to LOUT1
    es8388WriteReg(0x2A, 0xB8); // Right mixer: RDAC to ROUT1
    es8388WriteReg(0x2E, 0x1E); // LOUT1 volume (0 dB nominal)
    es8388WriteReg(0x2F, 0x1E); // ROUT1 volume (0 dB nominal)
    return true;
}

void i2sInit() {
    i2s_config_t cfg = {
        .mode = (i2s_mode_t)(I2S_MODE_MASTER | I2S_MODE_TX | I2S_MODE_RX),
        .sample_rate = SAMPLE_RATE,
        .bits_per_sample = I2S_BITS_PER_SAMPLE_16BIT,
        .channel_format = I2S_CHANNEL_FMT_RIGHT_LEFT,
        .communication_format = I2S_COMM_FORMAT_STAND_I2S,
        .intr_alloc_flags = ESP_INTR_FLAG_LEVEL1,
        .dma_buf_count = 6,
        .dma_buf_len = 240, // 5ms blocks @ 48 kHz
        .use_apll = true,
        .tx_desc_auto_clear = true,
        .fixed_mclk = SAMPLE_RATE * 256
    };
    i2s_pin_config_t pins = {
        .mck_io_num = PIN_I2S_MCLK,
        .bck_io_num = PIN_I2S_BCLK,
        .ws_io_num = PIN_I2S_WS,
        .data_out_num = PIN_I2S_DOUT,
        .data_in_num = PIN_I2S_DIN
    };
    i2s_driver_install(I2S_NUM_0, &cfg, 0, nullptr);
    i2s_set_pin(I2S_NUM_0, &pins);
}

void setPtt(bool enable) {
    pttActive = enable;
    digitalWrite(PIN_PTT_OUT, enable ? HIGH : LOW);
    if (enable) {
        lastPttRefreshMs = millis();
    }
    Serial.printf("PTT %d\n", enable ? 1 : 0);
}

void handleCommand(const String &rawLine) {
    String line = rawLine;
    line.trim();
    if (line.length() == 0) return;

    if (line.equalsIgnoreCase("PING")) {
        Serial.println("PONG");
    } else if (line.equalsIgnoreCase("ID?")) {
        Serial.println("WAVEDECK-ACC-BRIDGE v1.0");
    } else if (line.equalsIgnoreCase("PTT 1")) {
        setPtt(true);
    } else if (line.equalsIgnoreCase("PTT 0")) {
        setPtt(false);
    } else if (line.equalsIgnoreCase("PTT?")) {
        Serial.printf("PTT %d\n", pttActive ? 1 : 0);
    } else if (line.equalsIgnoreCase("SQL?")) {
        bool sqlOpen = (digitalRead(PIN_SQL_IN) == LOW);
        Serial.printf("SQL %d\n", sqlOpen ? 1 : 0);
    } else if (line.startsWith("GAIN ")) {
        int rxGain = 0, txPct = 80;
        if (sscanf(line.c_str() + 5, "%d %d", &rxGain, &txPct) == 2) {
            rxGain = constrain(rxGain, 0, 24);
            txPct = constrain(txPct, 0, 100);
            uint8_t pga = (uint8_t)(rxGain / 3); // 3 dB steps (0..8)
            es8388WriteReg(0x09, (pga << 4) | pga);
            uint8_t vol = (uint8_t)((txPct * 33) / 100); // 0..33 (0x00..0x21)
            es8388WriteReg(0x2E, vol);
            es8388WriteReg(0x2F, vol);
            Serial.printf("GAIN OK rx=%ddB tx=%d%%\n", rxGain, txPct);
        }
    } else if (line.startsWith("CAT_BAUD ")) {
        long baud = line.substring(9).toInt();
        if (baud >= 1200 && baud <= 115200) {
            CatSerial.updateBaudRate(baud);
            Serial.printf("CAT_BAUD %ld\n", baud);
        }
    } else if (line.startsWith("CAT ")) {
        String hexStr = line.substring(4);
        hexStr.replace(" ", "");
        for (size_t i = 0; i + 1 < hexStr.length(); i += 2) {
            uint8_t b = (uint8_t)strtol(hexStr.substring(i, i + 2).c_str(), nullptr, 16);
            CatSerial.write(b);
        }
    } else if (line.equalsIgnoreCase("MODE passthru")) {
        rawPassthroughMode = true;
        Serial.println("MODE PASSTHRU");
    } else {
        Serial.printf("ERR UNKNOWN_CMD: %s\n", line.c_str());
    }
}

void setup() {
    pinMode(PIN_PTT_OUT, OUTPUT);
    digitalWrite(PIN_PTT_OUT, LOW); // Fail-safe RX on boot
    pinMode(PIN_SQL_IN, INPUT_PULLUP);

    Serial.begin(115200);
    CatSerial.begin(19200, SERIAL_8N1, PIN_CAT_RX, PIN_CAT_TX);

    bool codecOk = es8388Init();
    i2sInit();
    usbAudio.begin();
    USB.begin();

    delay(500);
    Serial.printf("BOOT WAVEDECK-ACC-BRIDGE codec=%s\n", codecOk ? "OK" : "ERR");
}

void loop() {
    // 1. Hardware PTT Watchdog Failsafe (auto-unkey if host disconnects or stops refreshing)
    if (pttActive && (millis() - lastPttRefreshMs > PTT_WATCHDOG_MS)) {
        setPtt(false);
        Serial.println("WARN PTT_WATCHDOG_TIMEOUT");
    }

    // 2. Squelch / COS Edge Reporting
    bool sqlNow = (digitalRead(PIN_SQL_IN) == LOW);
    if (sqlNow != lastSqlState) {
        lastSqlState = sqlNow;
        if (!rawPassthroughMode) {
            Serial.printf("SQL %d\n", sqlNow ? 1 : 0);
        }
    }

    // 3. Bidirectional 48 kHz USB Audio <-> ES8388 I2S Pump
    static uint8_t audioBuf[480]; // 2.5ms stereo 16-bit frame
    size_t usbAvail = usbAudio.available();
    if (usbAvail > 0) {
        size_t toRead = min(usbAvail, sizeof(audioBuf));
        size_t got = usbAudio.read(audioBuf, toRead);
        size_t written = 0;
        i2s_write(I2S_NUM_0, audioBuf, got, &written, 0);
    }

    size_t i2sRead = 0;
    if (i2s_read(I2S_NUM_0, audioBuf, sizeof(audioBuf), &i2sRead, 0) == ESP_OK && i2sRead > 0) {
        usbAudio.write(audioBuf, i2sRead);
    }

    // 4. USB Serial <-> Command Parser / Raw CAT Passthrough
    if (rawPassthroughMode) {
        while (Serial.available()) {
            int c = Serial.read();
            if (c == 0x03) { // Ctrl+C exits raw passthrough back to command mode
                rawPassthroughMode = false;
                Serial.println("\nMODE CMD");
                break;
            }
            CatSerial.write((uint8_t)c);
        }
        while (CatSerial.available()) {
            Serial.write((uint8_t)CatSerial.read());
        }
    } else {
        while (Serial.available()) {
            char c = (char)Serial.read();
            if (c == '\n' || c == '\r') {
                if (cmdBuffer.length() > 0) {
                    handleCommand(cmdBuffer);
                    cmdBuffer = "";
                }
            } else if (cmdBuffer.length() < 256) {
                cmdBuffer += c;
            }
        }
        // Forward unsolicited CAT/CI-V bytes as hex frames
        if (CatSerial.available()) {
            Serial.print("CAT_RX ");
            while (CatSerial.available()) {
                Serial.printf("%02X", (uint8_t)CatSerial.read());
            }
            Serial.println();
        }
    }
}
