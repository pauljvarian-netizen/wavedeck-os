#!/usr/bin/env python3
"""WaveDeck OS Plugin — Live CW (Morse) Decoder on AUD0 Audio Waterfall Stream"""

import argparse
import asyncio
import json
import logging
import struct
import time
from typing import Dict, Optional

import numpy as np
import websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s [cw_decoder] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("cw_decoder")

AUDIO_MAGIC = 0x41554430

MORSE_TABLE: Dict[str, str] = {
    ".-": "A", "-...": "B", "-.-.": "C", "-..": "D", ".": "E", "..-.": "F",
    "--.": "G", "....": "H", "..": "I", ".---": "J", "-.-": "K", ".-..": "L",
    "--": "M", "-.": "N", "---": "O", ".--.": "P", "--.-": "Q", ".-.": "R",
    "...": "S", "-": "T", "..-": "U", "...-": "V", ".--": "W", "-..-": "X",
    "-.--": "Y", "--..": "Z", "-----": "0", ".----": "1", "..---": "2",
    "...--": "3", "....-": "4", ".....": "5", "-....": "6", "--...": "7",
    "---..": "8", "----.": "9", ".-.-.-": ".", "--..--": ",", "..--..": "?",
    "-..-.": "/", "-...-": "=", ".-.-.": "+", "...-.-": "<SK>",
}

class CWDecoder:
    def __init__(self, target_hz: float = 700.0):
        self.target_hz = target_hz
        self.noise_floor = -75.0
        self.peak_level = -55.0
        self.tone_on = False
        self.last_edge = time.monotonic()
        self.dit_sec = 0.065  # ~18 WPM initial estimate
        self.symbols = ""
        self.char_flushed = True
        self.word_flushed = True

    def process_bins(self, max_hz: float, bins: np.ndarray) -> Optional[str]:
        now = time.monotonic()
        idx = int(round((self.target_hz / max_hz) * (len(bins) - 1)))
        idx = max(1, min(len(bins) - 2, idx))
        sig_db = float(np.max(bins[idx - 1 : idx + 2]))

        # Adaptive envelope tracking
        if sig_db < self.noise_floor:
            self.noise_floor = 0.9 * self.noise_floor + 0.1 * sig_db
        else:
            self.noise_floor = 0.995 * self.noise_floor + 0.005 * sig_db

        if sig_db > self.peak_level:
            self.peak_level = 0.7 * self.peak_level + 0.3 * sig_db
        else:
            self.peak_level = 0.985 * self.peak_level + 0.015 * max(sig_db, self.noise_floor + 8.0)

        thresh = self.noise_floor + 0.55 * max(8.0, self.peak_level - self.noise_floor)
        is_on = sig_db > thresh

        if is_on != self.tone_on:
            dur = now - self.last_edge
            self.last_edge = now
            self.tone_on = is_on

            if not is_on and dur >= 0.018:
                # Tone just ended -> classify dit vs dah
                if dur < self.dit_sec * 2.0:
                    self.symbols += "."
                    self.dit_sec = 0.8 * self.dit_sec + 0.2 * max(0.03, min(0.14, dur))
                else:
                    self.symbols += "-"
                    self.dit_sec = 0.85 * self.dit_sec + 0.15 * max(0.03, min(0.14, dur / 3.0))
                self.char_flushed = False
                self.word_flushed = False
            return None

        # Silence gap checks while key is up
        if not self.tone_on:
            gap = now - self.last_edge
            if not self.char_flushed and self.symbols and gap >= self.dit_sec * 2.4:
                ch = MORSE_TABLE.get(self.symbols, "?")
                self.symbols = ""
                self.char_flushed = True
                return ch
            if self.char_flushed and not self.word_flushed and gap >= self.dit_sec * 6.0:
                self.word_flushed = True
                return " "
        return None

async def run_plugin(ws_url: str, default_hz: float) -> None:
    decoder = CWDecoder(target_hz=default_hz)
    log.info(f"Connecting to {ws_url} (tracking RX offset {default_hz:.0f} Hz)...")
    async with websockets.connect(ws_url) as ws:
        log.info("Connected! Listening for CW tones on AUD0 stream...")
        async for msg in ws:
            if isinstance(msg, bytes) and len(msg) > 8:
                magic, max_hz = struct.unpack("<If", msg[:8])
                if magic == AUDIO_MAGIC:
                    bins = np.frombuffer(msg[8:], dtype=np.float32)
                    out = decoder.process_bins(max_hz, bins)
                    if out:
                        await ws.send(json.dumps({
                            "cmd": "PUBLISH",
                            "event": "modem.decode",
                            "data": {"protocol": "CW", "offset_hz": round(decoder.target_hz), "text": out},
                        }))
            elif isinstance(msg, str):
                ev = json.loads(msg)
                if ev.get("event") == "modem.rx_offset":
                    decoder.target_hz = float(ev.get("data", {}).get("hz", decoder.target_hz))
                    log.info(f"Updated CW RX offset -> {decoder.target_hz:.0f} Hz")

async def run_forever(ws_url: str, default_hz: float) -> None:
    while True:
        try:
            await run_plugin(ws_url, default_hz)
        except Exception as e:
            log.warning(f"Bus not ready ({e}), retrying in 1.5s...")
            await asyncio.sleep(1.5)

def main() -> None:
    ap = argparse.ArgumentParser(description="WaveDeck OS Live CW Decoder Plugin")
    ap.add_argument("--ws", default="ws://127.0.0.1:8765", help="WaveDeck WebSocket bus URL")
    ap.add_argument("--hz", type=float, default=700.0, help="Initial CW audio pitch in Hz")
    args = ap.parse_args()
    try:
        asyncio.run(run_forever(args.ws, args.hz))
    except KeyboardInterrupt:
        log.info("CW decoder plugin stopped.")

if __name__ == "__main__":
    main()
