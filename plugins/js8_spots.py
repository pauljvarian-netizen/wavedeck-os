#!/usr/bin/env python3
import os, sys
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")
"""WaveDeck OS Plugin — JS8Call Companion Bridge (RX Spots, Launch & In-Cockpit TX)"""

import argparse
import asyncio
import json
import logging
import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Optional

import websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s [js8_spots] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("js8_spots")

def find_js8call_bin() -> Optional[str]:
    local_bin = Path.home() / ".local/bin/js8call"
    if local_bin.exists():
        return str(local_bin)
    return shutil.which("js8call")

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
            "call": call,
            "rf_hz": rf_hz,
            "offset_hz": offset_hz,
            "snr": snr,
            "text": display_text,
        }
    return None

async def run_plugin(ws_url: str, js8_host: str, tcp_port: int) -> None:
    dial_hz = 14_078_000
    tcp_writer: Optional[asyncio.StreamWriter] = None
    js8_connected = False

    async with websockets.connect(ws_url) as ws:
        log.info(f"Connected to {ws_url} — JS8Call companion bridge active (TCP {tcp_port})")

        async def publish_status(connected: bool):
            nonlocal js8_connected
            js8_connected = connected
            await ws.send(json.dumps({
                "cmd": "PUBLISH",
                "event": "js8.status",
                "data": {"connected": connected, "available": bool(find_js8call_bin())},
            }))

        await publish_status(False)

        async def tcp_loop():
            nonlocal tcp_writer, dial_hz
            while True:
                try:
                    reader, writer = await asyncio.open_connection(js8_host, tcp_port)
                    tcp_writer = writer
                    log.info(f"Connected to JS8Call TCP API at {js8_host}:{tcp_port}")
                    await publish_status(True)
                    while True:
                        line = await reader.readline()
                        if not line:
                            break
                        parsed = parse_js8_frame(line.decode("utf-8", errors="ignore"), dial_hz)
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
                except Exception:
                    pass
                finally:
                    if tcp_writer:
                        tcp_writer = None
                    if js8_connected:
                        log.info("JS8Call TCP disconnected.")
                        await publish_status(False)
                await asyncio.sleep(2.5)

        async def bus_loop():
            nonlocal dial_hz
            async for raw in ws:
                if not isinstance(raw, str):
                    continue
                ev = json.loads(raw)
                ename = ev.get("event", "")
                edata = ev.get("data") or {}
                if ename == "rig.state":
                    dial_hz = int(edata.get("freq_hz", dial_hz))
                elif ename == "js8.query":
                    await publish_status(js8_connected)
                elif ename == "js8.launch":
                    bin_path = find_js8call_bin()
                    if bin_path and not js8_connected:
                        log.info(f"Launching JS8Call: {bin_path}")
                        subprocess.Popen([bin_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
                elif ename == "js8.tx":
                    text = str(edata.get("text", "")).strip()
                    if text and tcp_writer:
                        frame = json.dumps({"type": "TX.SEND_MESSAGE", "value": text, "params": {}}) + "\n"
                        tcp_writer.write(frame.encode("utf-8"))
                        await tcp_writer.drain()
                        log.info(f"Queued JS8 TX: {text}")
                        await ws.send(json.dumps({
                            "cmd": "PUBLISH",
                            "event": "modem.decode",
                            "data": {"protocol": "JS8", "text": f"[JS8 TX] {text}\n"},
                        }))

        t1 = asyncio.create_task(tcp_loop())
        t2 = asyncio.create_task(bus_loop())
        try:
            await asyncio.gather(t1, t2)
        finally:
            t1.cancel()
            t2.cancel()

async def run_forever(ws_url: str, js8_host: str, tcp_port: int) -> None:
    while True:
        try:
            await run_plugin(ws_url, js8_host, tcp_port)
        except Exception as e:
            log.warning(f"WaveDeck bus not ready ({e}), retrying in 1.5s...")
            await asyncio.sleep(1.5)

def main() -> None:
    ap = argparse.ArgumentParser(description="WaveDeck OS JS8Call Companion Bridge")
    ap.add_argument("--ws", default="ws://127.0.0.1:8765", help="WaveDeck WebSocket bus URL")
    ap.add_argument("--host", default="127.0.0.1", help="JS8Call TCP host")
    ap.add_argument("--tcp-port", type=int, default=2442, help="JS8Call TCP server port")
    args = ap.parse_args()
    try:
        asyncio.run(run_forever(args.ws, args.host, args.tcp_port))
    except KeyboardInterrupt:
        log.info("JS8Call bridge stopped.")

if __name__ == "__main__":
    main()
