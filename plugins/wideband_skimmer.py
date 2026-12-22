#!/usr/bin/env python3
import os, sys
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")
"""WaveDeck OS — Wideband RF Skimmer & UDP Spectrum Feed Plugin
Subscribes to the 2.00 MHz RF spectrum stream on ws://127.0.0.1:8765, detects active
out-of-passband CW/digital/SSB signals across the entire panadapter span, publishes
click-to-QSY spot.rf markers, and exposes a local UDP skimmer feed on 127.0.0.1:7373.
"""

import asyncio
import json
import logging
import socket
import struct
import time
from typing import Dict, List, Tuple

import numpy as np
import websockets

logging.basicConfig(level=logging.INFO, format="[wideband_skimmer] %(message)s")
log = logging.getLogger("wideband_skimmer")

WS_URL = "ws://127.0.0.1:8765"
UDP_HOST = "127.0.0.1"
UDP_PORT = 7373

SUBBANDS: List[Tuple[int, int, str]] = [
    (1_800_000, 1_840_000, "CW"),
    (3_500_000, 3_570_000, "CW"),
    (3_570_000, 3_600_000, "DIGI"),
    (7_000_000, 7_040_000, "CW"),
    (7_040_000, 7_100_000, "DIGI"),
    (10_100_000, 10_130_000, "CW"),
    (10_130_000, 10_150_000, "DIGI"),
    (14_000_000, 14_070_000, "CW"),
    (14_070_000, 14_115_000, "DIGI"),
    (14_150_000, 14_350_000, "SSB"),
    (18_068_000, 18_095_000, "CW"),
    (18_095_000, 18_110_000, "DIGI"),
    (21_000_000, 21_070_000, "CW"),
    (21_070_000, 21_150_000, "DIGI"),
    (21_200_000, 21_450_000, "SSB"),
    (24_890_000, 24_915_000, "CW"),
    (28_000_000, 28_070_000, "CW"),
    (28_070_000, 28_190_000, "DIGI"),
    (28_300_000, 29_700_000, "SSB"),
    (50_000_000, 50_100_000, "CW"),
    (50_300_000, 50_330_000, "DIGI"),
]

def classify_freq(freq_hz: int) -> str:
    for lo, hi, label in SUBBANDS:
        if lo <= freq_hz <= hi:
            return label
    return "RF"

async def skimmer_loop() -> None:
    udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    last_spot_ts: Dict[str, float] = {}
    vfo_hz = 14_074_000
    is_tx = False
    last_scan = 0.0

    while True:
        try:
            async with websockets.connect(WS_URL, max_size=2**20) as ws:
                log.info(f"Connected to {WS_URL} | UDP skimmer feed active on {UDP_HOST}:{UDP_PORT}")
                async for raw in ws:
                    if isinstance(raw, str):
                        try:
                            msg = json.loads(raw)
                            if msg.get("event") == "rig.state":
                                data = msg.get("data", {})
                                vfo_hz = int(data.get("freq_hz", vfo_hz))
                                is_tx = bool(data.get("tx", False))
                        except Exception:
                            pass
                        continue

                    # Binary frame check: RF spectrum frame starts with <dI (12 bytes) + N*4 float32
                    # Audio frames start with 0x41554430 ("AUD0")
                    if is_tx or len(raw) < 12 + 256 * 4:
                        continue
                    magic = struct.unpack("<I", raw[:4])[0]
                    if magic == 0x41554430:
                        continue

                    now = time.time()
                    if now - last_scan < 2.0:
                        continue
                    last_scan = now

                    center_hz, sample_rate = struct.unpack("<dI", raw[:12])
                    bins = np.frombuffer(raw[12:], dtype=np.float32)
                    n_bins = len(bins)
                    if n_bins < 64 or sample_rate <= 0:
                        continue

                    # Estimate noise floor via median + 14 dB threshold
                    noise_floor = float(np.median(bins))
                    thresh = noise_floor + 14.0
                    bin_hz = sample_rate / n_bins
                    start_hz = center_hz - (sample_rate / 2.0)

                    peaks = []
                    # Find local maxima above threshold, ignoring +/- 4 kHz around current VFO
                    for i in range(2, n_bins - 2):
                        val = float(bins[i])
                        if val < thresh:
                            continue
                        if val >= bins[i - 1] and val >= bins[i + 1] and val >= bins[i - 2] and val >= bins[i + 2]:
                            f_hz = int(round(start_hz + i * bin_hz))
                            if abs(f_hz - vfo_hz) < 4000:
                                continue
                            snr_db = int(round(val - noise_floor))
                            peaks.append((snr_db, f_hz))

                    peaks.sort(reverse=True)
                    top_peaks = peaks[:12]

                    # Broadcast wideband peak snapshot to local UDP skimmer feed (port 7373)
                    udp_payload = json.dumps({
                        "type": "skimmer.scan",
                        "center_hz": int(center_hz),
                        "sample_rate": int(sample_rate),
                        "noise_floor_db": round(noise_floor, 1),
                        "peaks": [{"freq_hz": f, "snr": s, "mode": classify_freq(f)} for s, f in top_peaks],
                        "ts": now,
                    }).encode("utf-8")
                    udp_sock.sendto(udp_payload, (UDP_HOST, UDP_PORT))

                    # Publish top 6 distinct out-of-passband spots onto WaveDeck waterfall
                    for snr_db, f_hz in top_peaks[:6]:
                        tag_mode = classify_freq(f_hz)
                        # Bucket by 2 kHz so slight drift reuses the same waterfall tag
                        bucket_khz = round(f_hz / 1000.0, 1)
                        call_tag = f"{tag_mode} {bucket_khz:.1f}"
                        if now - last_spot_ts.get(call_tag, 0.0) >= 8.0:
                            last_spot_ts[call_tag] = now
                            await ws.send(json.dumps({
                                "cmd": "PUBLISH",
                                "event": "spot.rf",
                                "data": {
                                    "call": call_tag,
                                    "freq_hz": f_hz,
                                    "snr": snr_db,
                                    "text": f"SKIM: {tag_mode} activity +{snr_db} dB",
                                    "ts": now,
                                },
                            }))
        except Exception as e:
            log.debug(f"Reconnecting to bus ({e})...")
            await asyncio.sleep(2.0)

if __name__ == "__main__":
    try:
        asyncio.run(skimmer_loop())
    except KeyboardInterrupt:
        pass
