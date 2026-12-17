#!/usr/bin/env python3
"""WaveDeck OS Plugin — JS8Call JSON API Bridge (TCP 2442 & UDP 2242)"""

import argparse
import asyncio
import json
import logging
import re
import time
from typing import Optional

import websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s [js8_spots] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("js8_spots")


def extract_callsign(text: str, params: dict) -> str:
    for key in ("CALL", "FROM", "CALLSIGN"):
        val = str(params.get(key, "")).strip().strip("<>")
        if val:
            return val
    for tok in text.split():
        clean = tok.strip("<>:,")
        if re.match(r"^[A-Z0-9]{1,3}[0-9][A-Z0-9]{1,4}(/[A-Z0-9]+)?$", clean) and not re.match(r"^[A-R]{2}[0-9]{2}$", clean):
            return clean
    return "JS8"


def parse_js8_frame(raw_line: str, fallback_dial_hz: int) -> Optional[dict]:
    raw_line = raw_line.strip()
    if not raw_line:
        return None
    try:
        msg = json.loads(raw_line)
    except json.JSONDecodeError:
        return None

    mtype = msg.get("type", "")
    params = msg.get("params") or {}
    value = str(msg.get("value") or params.get("TEXT") or "").strip()

    if mtype == "RIG.FREQ":
        freq = int(params.get("FREQ") or 0)
        return {"kind": "dial", "dial_hz": freq} if freq > 0 else None

    if mtype in ("RX.DIRECTED", "RX.ACTIVITY", "RX.SPOT"):
        dial_hz = int(params.get("DIAL") or fallback_dial_hz)
        offset_hz = int(params.get("OFFSET") or 1500)
        snr = int(params.get("SNR") or 0)
        grid = str(params.get("GRID") or "").strip()
        call = extract_callsign(value, params)
        rf_hz = int(params.get("FREQ") or (dial_hz + offset_hz))

        display_text = value if value else f"{call} {grid}".strip()
        if grid and grid not in display_text:
            display_text = f"{display_text} [{grid}]"

        return {
            "kind": "spot",
            "mtype": mtype,
            "call": call,
            "rf_hz": rf_hz,
            "offset_hz": offset_hz,
            "snr": snr,
            "text": display_text,
        }
    return None


class JS8UdpProtocol(asyncio.DatagramProtocol):
    def __init__(self, queue: asyncio.Queue):
        self.queue = queue

    def datagram_received(self, data: bytes, addr):
        for line in data.decode("utf-8", errors="ignore").splitlines():
            self.queue.put_nowait(line)


async def tcp_reader_loop(host: str, port: int, queue: asyncio.Queue) -> None:
    while True:
        try:
            reader, _writer = await asyncio.open_connection(host, port)
            log.info(f"Connected to JS8Call TCP API at {host}:{port}")
            while True:
                line = await reader.readline()
                if not line:
                    break
                await queue.put(line.decode("utf-8", errors="ignore"))
            log.info("JS8Call TCP disconnected, waiting for reconnect...")
        except Exception:
            await asyncio.sleep(3.0)


async def run_plugin(ws_url: str, js8_host: str, tcp_port: int, udp_port: int) -> None:
    dial_hz = 14_078_000
    line_queue: asyncio.Queue[str] = asyncio.Queue()
    loop = asyncio.get_running_loop()

    transport, _ = await loop.create_datagram_endpoint(
        lambda: JS8UdpProtocol(line_queue),
        local_addr=("127.0.0.1", udp_port),
    )
    tcp_task = asyncio.create_task(tcp_reader_loop(js8_host, tcp_port, line_queue))

    async with websockets.connect(ws_url) as ws:
        log.info(f"Connected to {ws_url} — JS8Call bridge active (TCP {tcp_port} / UDP {udp_port})")

        async def listen_bus():
            nonlocal dial_hz
            async for msg in ws:
                if isinstance(msg, str):
                    ev = json.loads(msg)
                    if ev.get("event") == "rig.state":
                        dial_hz = int(ev.get("data", {}).get("freq_hz", dial_hz))

        bus_task = asyncio.create_task(listen_bus())
        try:
            while True:
                raw = await line_queue.get()
                parsed = parse_js8_frame(raw, dial_hz)
                if not parsed:
                    continue
                if parsed["kind"] == "dial":
                    dial_hz = parsed["dial_hz"]
                    continue

                await ws.send(json.dumps({
                    "cmd": "PUBLISH",
                    "event": "spot.rf",
                    "data": {
                        "call": parsed["call"],
                        "freq_hz": parsed["rf_hz"],
                        "snr": parsed["snr"],
                        "text": f"JS8: {parsed['text']}",
                        "ts": time.time(),
                    },
                }))
                await ws.send(json.dumps({
                    "cmd": "PUBLISH",
                    "event": "modem.decode",
                    "data": {
                        "protocol": "JS8",
                        "text": f"[JS8 | {parsed['snr']:+d} dB | {parsed['offset_hz']} Hz] {parsed['text']}\n",
                    },
                }))
        finally:
            bus_task.cancel()
            tcp_task.cancel()
            transport.close()


async def run_forever(ws_url: str, js8_host: str, tcp_port: int, udp_port: int) -> None:
    while True:
        try:
            await run_plugin(ws_url, js8_host, tcp_port, udp_port)
        except Exception as e:
            log.warning(f"WaveDeck bus not ready ({e}), retrying in 1.5s...")
            await asyncio.sleep(1.5)


def main() -> None:
    ap = argparse.ArgumentParser(description="WaveDeck OS JS8Call Spot & Message Bridge")
    ap.add_argument("--ws", default="ws://127.0.0.1:8765", help="WaveDeck WebSocket bus URL")
    ap.add_argument("--host", default="127.0.0.1", help="JS8Call API host")
    ap.add_argument("--tcp-port", type=int, default=2442, help="JS8Call TCP server port")
    ap.add_argument("--udp-port", type=int, default=2242, help="JS8Call UDP server port")
    args = ap.parse_args()
    try:
        asyncio.run(run_forever(args.ws, args.host, args.tcp_port, args.udp_port))
    except KeyboardInterrupt:
        log.info("JS8Call bridge stopped.")


if __name__ == "__main__":
    main()
