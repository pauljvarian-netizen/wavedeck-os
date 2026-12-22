#include <Arduino.h>
#include <Wire.h>
#include <ESP_I2S.h>
#include "USB.h"

static constexpr int PIN_I2C_SDA = 8, PIN_I2C_SCL = 9;
static constexpr int PIN_I2S_MCLK = 4, PIN_I2S_BCLK = 5, PIN_I2S_WS = 6, PIN_I2S_DOUT = 7, PIN_I2S_DIN = 15;
static constexpr int PIN_PTT_OUT = 16, PIN_SQL_IN = 17, PIN_CAT_TX = 18, PIN_CAT_RX = 21;
static constexpr uint8_t ES8388_ADDR = 0x10;
static constexpr uint32_t SAMPLE_RATE = 48000, PTT_WATCHDOG_MS = 3000;

I2SClass I2S;
HardwareSerial CatSerial(1);
static bool pttActive = false, lastSqlState = false, rawPassthroughMode = false;
static uint32_t lastPttRefreshMs = 0;
static String cmdBuffer;

bool es8388WriteReg(uint8_t reg, uint8_t val) {
    Wire.beginTransmission(ES8388_ADDR); Wire.write(reg); Wire.write(val);
    return Wire.endTransmission() == 0;
}

bool es8388Init() {
    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, 400000);
    if (!es8388WriteReg(0x00, 0x80)) return false;
    delay(10);
    uint8_t regs[][2] = {{0x00,0x05},{0x01,0x40},{0x02,0x00},{0x03,0x00},{0x04,0x3C},{0x08,0x00},{0x09,0x00},{0x0A,0x00},{0x0C,0x0C},{0x0D,0x02},{0x10,0x00},{0x11,0x00},{0x17,0x18},{0x18,0x02},{0x1A,0x00},{0x1B,0x00},{0x27,0xB8},{0x2A,0xB8},{0x2E,0x1E},{0x2F,0x1E}};
    for (auto &r : regs) es8388WriteReg(r[0], r[1]);
    return true;
}

void setPtt(bool enable) {
    pttActive = enable; digitalWrite(PIN_PTT_OUT, enable ? HIGH : LOW);
    if (enable) lastPttRefreshMs = millis();
    Serial.printf("PTT %d\n", enable ? 1 : 0);
}

void handleCommand(const String &rawLine) {
    String line = rawLine; line.trim();
    if (!line.length()) return;
    if (line.equalsIgnoreCase("PING")) Serial.println("PONG");
    else if (line.equalsIgnoreCase("ID?")) Serial.println("WAVEDECK-ACC-BRIDGE v1.0");
    else if (line.equalsIgnoreCase("PTT 1")) setPtt(true);
    else if (line.equalsIgnoreCase("PTT 0")) setPtt(false);
    else if (line.equalsIgnoreCase("PTT?")) Serial.printf("PTT %d\n", pttActive ? 1 : 0);
    else if (line.equalsIgnoreCase("SQL?")) Serial.printf("SQL %d\n", (digitalRead(PIN_SQL_IN) == LOW) ? 1 : 0);
    else if (line.startsWith("GAIN ")) {
        int rxG = 0, txP = 80;
        if (sscanf(line.c_str() + 5, "%d %d", &rxG, &txP) == 2) {
            uint8_t pga = (uint8_t)(constrain(rxG, 0, 24) / 3), vol = (uint8_t)((constrain(txP, 0, 100) * 33) / 100);
            es8388WriteReg(0x09, (pga << 4) | pga); es8388WriteReg(0x2E, vol); es8388WriteReg(0x2F, vol);
            Serial.printf("GAIN OK rx=%ddB tx=%d%%\n", rxG, txP);
        }
    } else if (line.startsWith("CAT_BAUD ")) {
        long b = line.substring(9).toInt();
        if (b >= 1200 && b <= 115200) { CatSerial.updateBaudRate(b); Serial.printf("CAT_BAUD %ld\n", b); }
    } else if (line.startsWith("CAT ")) {
        String h = line.substring(4); h.replace(" ", "");
        for (size_t i = 0; i + 1 < h.length(); i += 2) CatSerial.write((uint8_t)strtol(h.substring(i, i + 2).c_str(), nullptr, 16));
    } else if (line.equalsIgnoreCase("MODE passthru")) { rawPassthroughMode = true; Serial.println("MODE PASSTHRU"); }
    else Serial.printf("ERR UNKNOWN_CMD: %s\n", line.c_str());
}

void setup() {
    pinMode(PIN_PTT_OUT, OUTPUT); digitalWrite(PIN_PTT_OUT, LOW); pinMode(PIN_SQL_IN, INPUT_PULLUP);
    Serial.begin(115200); CatSerial.begin(19200, SERIAL_8N1, PIN_CAT_RX, PIN_CAT_TX);
    bool codecOk = es8388Init();
    I2S.setPins(PIN_I2S_BCLK, PIN_I2S_WS, PIN_I2S_DOUT, PIN_I2S_DIN, PIN_I2S_MCLK);
    I2S.begin(I2S_MODE_STD, SAMPLE_RATE, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO);
    USB.begin(); delay(500);
    Serial.printf("BOOT WAVEDECK-ACC-BRIDGE codec=%s\n", codecOk ? "OK" : "ERR");
}

void loop() {
    if (pttActive && (millis() - lastPttRefreshMs > PTT_WATCHDOG_MS)) { setPtt(false); Serial.println("WARN PTT_WATCHDOG_TIMEOUT"); }
    bool sqlNow = (digitalRead(PIN_SQL_IN) == LOW);
    if (sqlNow != lastSqlState) { lastSqlState = sqlNow; if (!rawPassthroughMode) Serial.printf("SQL %d\n", sqlNow ? 1 : 0); }
    if (rawPassthroughMode) {
        while (Serial.available()) { int c = Serial.read(); if (c == 0x03) { rawPassthroughMode = false; Serial.println("\nMODE CMD"); break; } CatSerial.write((uint8_t)c); }
        while (CatSerial.available()) Serial.write((uint8_t)CatSerial.read());
    } else {
        while (Serial.available()) {
            char c = (char)Serial.read();
            if (c == '\n' || c == '\r') { if (cmdBuffer.length()) { handleCommand(cmdBuffer); cmdBuffer = ""; } }
            else if (cmdBuffer.length() < 256) cmdBuffer += c;
        }
        if (CatSerial.available()) { Serial.print("CAT_RX "); while (CatSerial.available()) Serial.printf("%02X", (uint8_t)CatSerial.read()); Serial.println(); }
    }
}
