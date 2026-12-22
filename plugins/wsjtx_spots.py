#!/usr/bin/env python3
import os, sys
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")
"""WaveDeck OS Plugin — WSJT-X / JS8Call UDP Spot Bridge & Waterfall Overlay"""

import argparse
import asyncio
import json
import logging
import re
import struct
import time
from typing import Optional, Tuple

import websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s [wsjtx_spots] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("wsjtx_spots")

WSJTX_MAGIC = 0xADBCCBDA

def _read_qstring(buf: bytes, offset: int) -> Tuple[str, int]:
    if offset + 4 > len(buf):
        return "", len(buf)
    length = struct.unpack(">I", buf[offset : offset + 4])[0]
    offset += 4
    if length == 0xFFFFFFFF or length == 0:
        return "", offset
    end = min(len(buf), offset + length)
    return buf[offset:end].decode("utf-8", errors="ignore"), end

def parse_wsjtx_packet(data: bytes) -> Optional[dict]:
    if len(data) < 12:
        return None
    magic, _schema, msg_type = struct.unpack(">III", data[:12])
    if magic != WSJTX_MAGIC:
        return None

    client_id, pos = _read_qstring(data, 12)
    # Type 1: Status (contains active dial frequency)
    if msg_type == 1 and pos + 8 <= len(data):
        dial_hz = struct.unpack(">Q", data[pos : pos + 8])[0]
        return {"type": "status", "dial_hz": int(dial_hz)}

    # Type 2: Decode
    if msg_type == 2 and pos + 1 + 4 + 4 + 8 + 4 <= len(data):
        is_new = data[pos] != 0
        pos += 1
        _time_ms, snr, _dt, delta_hz = struct.unpack(">IidI", data[pos : pos + 20])
        pos += 20
        _mode, pos = _read_qstring(data, pos)
        text, pos = _read_qstring(data, pos)
        if is_new and text:
            return {"type": "decode", "snr": int(snr), "delta_hz": int(delta_hz), "text": text.strip()}
    return None

def extract_callsign(msg_text: str) -> str:
    tokens = msg_text.split()
    for tok in reversed(tokens):
        clean = tok.strip("<>")
        if re.match(r"^[A-Z0-9]{1,3}[0-9][A-Z0-9]{1,4}(/[A-Z0-9]+)?$", clean) and not re.match(r"^[A-R]{2}[0-9]{2}$", clean):
            return clean
    return tokens[0] if tokens else "DX"

class UDPProtocol(asyncio.DatagramProtocol):
    def __init__(self, queue: asyncio.Queue):
        self.queue = queue

    def datagram_received(self, data: bytes, addr) -> None:
        parsed = parse_wsjtx_packet(data)
        if parsed:
            self.queue.put_nowait(parsed)

async def run_plugin(ws_url: str, udp_host: str, udp_port: int) -> None:
    queue: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()
    transport, _ = await loop.create_datagram_endpoint(
        lambda: UDPProtocol(queue), local_addr=(udp_host, udp_port), reuse_address=True
    )
    log.info(f"Listening for WSJT-X / JS8Call UDP packets on {udp_host}:{udp_port}")

    dial_hz = 14_074_000
    try:
        async with websockets.connect(ws_url) as ws:
            log.info(f"Connected to WaveDeck Event Bus at {ws_url}")
            while True:
                pkt = await queue.get()
                if pkt["type"] == "status" and pkt["dial_hz"] > 0:
                    dial_hz = pkt["dial_hz"]
                elif pkt["type"] == "decode":
                    rf_hz = dial_hz + pkt["delta_hz"]
                    call = extract_callsign(pkt["text"])
                    snr_str = f"{pkt['snr']:+d} dB"
                    await ws.send(json.dumps({
                        "cmd": "PUBLISH",
                        "event": "spot.rf",
                        "data": {"call": call, "freq_hz": rf_hz, "snr": pkt["snr"], "text": pkt["text"], "ts": time.time()},
                    }))
                    await ws.send(json.dumps({
                        "cmd": "PUBLISH",
                        "event": "modem.decode",
                        "data": {"protocol": "FT8", "text": f"[{snr_str}] {pkt['text']}\n"},
                    }))
    finally:
        transport.close()

async def run_sim(ws_url: str) -> None:
    samples = [
        ("K4ABC", 14074850, -6, "CQ K4ABC EM64"),
        ("W1AW", 14075320, 4, "K4ABC W1AW FN31"),
        ("VE3XYZ", 14076100, -12, "CQ DX VE3XYZ FN03"),
    ]
    async with websockets.connect(ws_url) as ws:
        log.info("Connected in --sim mode, emitting test FT8 spots every 5s...")
        idx = 0
        while True:
            call, f_hz, snr, txt = samples[idx % len(samples)]
            idx += 1
            await ws.send(json.dumps({"cmd": "PUBLISH", "event": "spot.rf", "data": {"call": call, "freq_hz": f_hz, "snr": snr, "text": txt, "ts": time.time()}}))
            await ws.send(json.dumps({"cmd": "PUBLISH", "event": "modem.decode", "data": {"protocol": "FT8", "text": f"[{snr:+d} dB] {txt}\n"}}))
            await asyncio.sleep(5.0)

def main() -> None:
    ap = argparse.ArgumentParser(description="WaveDeck OS WSJT-X/JS8Call UDP Spot Plugin")
    ap.add_argument("--ws", default="ws://127.0.0.1:8765", help="WaveDeck WebSocket bus URL")
    ap.add_argument("--udp-host", default="0.0.0.0", help="WSJT-X UDP bind host")
    ap.add_argument("--udp-port", type=int, default=2237, help="WSJT-X UDP port (default: 2237)")
    ap.add_argument("--sim", action="store_true", help="Emit simulated FT8 spots for testing")
    args = ap.parse_args()
    try:
        asyncio.run(run_sim(args.ws) if args.sim else run_plugin(args.ws, args.udp_host, args.udp_port))
    except KeyboardInterrupt:
        log.info("WSJT-X spot plugin stopped.")

if __name__ == "__main__":
    main()
