#!/usr/bin/env python3
import os, sys
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")
"""WaveDeck OS Plugin — QLog Generic ADIF UDP Bridge"""

import argparse
import asyncio
import json
import logging
import socket
from datetime import datetime, timezone
import websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s [qlog_logger] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("qlog_logger")

BAND_RANGES = [
    (1_800_000, 2_000_000, "160m"),
    (3_500_000, 4_000_000, "80m"),
    (5_330_000, 5_405_000, "60m"),
    (7_000_000, 7_300_000, "40m"),
    (10_100_000, 10_150_000, "30m"),
    (14_000_000, 14_350_000, "20m"),
    (18_068_000, 18_168_000, "17m"),
    (21_000_000, 21_450_000, "15m"),
    (24_890_000, 24_990_000, "12m"),
    (28_000_000, 29_700_000, "10m"),
    (50_000_000, 54_000_000, "6m"),
]

def freq_to_band(freq_hz: float) -> str:
    for lo, hi, band in BAND_RANGES:
        if lo <= freq_hz <= hi:
            return band
    return "20m"

def adif_field(tag: str, value: str) -> str:
    clean = str(value).strip()
    return f"<{tag.upper()}:{len(clean)}>{clean}"

def build_adif_record(data: dict) -> str:
    now = datetime.now(timezone.utc)
    freq_hz = float(data.get("freq_hz", 14_074_000))
    freq_mhz = f"{freq_hz / 1_000_000:.6f}"
    band = freq_to_band(freq_hz)

    raw_mode = str(data.get("mode", "FT8")).upper()
    mode_map = {
        "DATA-U": "FT8",
        "DATA-L": "FT8",
        "CW-U": "CW",
        "CW-L": "CW",
        "USB": "SSB",
        "LSB": "SSB",
        "JS8": "JS8",
        "PSK31": "PSK31",
        "RTTY": "RTTY",
    }
    adif_mode = mode_map.get(raw_mode, raw_mode)
    default_rst = "-10" if adif_mode in ("FT8", "JS8") else "599"

    fields = [
        adif_field("CALL", str(data.get("call", "")).upper()),
        adif_field("BAND", band),
        adif_field("FREQ", freq_mhz),
        adif_field("MODE", adif_mode),
        adif_field("RST_SENT", data.get("rst_sent") or default_rst),
        adif_field("RST_RCVD", data.get("rst_rcvd") or default_rst),
        adif_field("QSO_DATE", now.strftime("%Y%m%d")),
        adif_field("TIME_ON", now.strftime("%H%M%S")),
        adif_field("QSO_DATE_OFF", now.strftime("%Y%m%d")),
        adif_field("TIME_OFF", now.strftime("%H%M%S")),
    ]
    if data.get("grid") and re.match(r"^[A-R]{2}[0-9]{2}([A-X]{2})?$", str(data["grid"]).strip(), re.I):
        fields.append(adif_field("GRIDSQUARE", str(data["grid"]).upper()))
    if data.get("comment"):
        fields.append(adif_field("COMMENT", data["comment"]))

    return "<ADIF_VER:5>3.1.4 <EOH>\n" + " ".join(fields) + " <EOR>\n"

import os, re
ADI_PATH = os.path.join("logs", "wavedeck_qso.adi")

def load_adi_records() -> list[dict]:
    if not os.path.exists(ADI_PATH):
        return []
    recs = []
    with open(ADI_PATH, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if "<CALL:" not in line:
                continue
            row = {k.lower(): v for k, v in re.findall(r"<([A-Z0-9_]+):\d+>([^<]+)", line)}
            if row.get("call"):
                recs.append({k: v.strip() for k, v in row.items()})
    return recs

async def run_plugin(ws_url: str, udp_host: str, udp_port: int) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    async with websockets.connect(ws_url) as ws:
        log.info(f"Connected to {ws_url} — Native ADIF Logbook + UDP bridge ready")
        await ws.send(json.dumps({"cmd": "PUBLISH", "event": "qlog.history", "data": {"records": load_adi_records()}}))
        async for raw in ws:
            if not isinstance(raw, str):
                continue
            ev = json.loads(raw)
            en = ev.get("event")
            if en == "qlog.fetch":
                await ws.send(json.dumps({"cmd": "PUBLISH", "event": "qlog.history", "data": {"records": load_adi_records()}}))
                continue
            if en != "qlog.log":
                continue
            data = ev.get("data") or {}
            call = str(data.get("call", "")).strip().upper()
            if not call:
                continue

            adif_payload = build_adif_record(data)
            sock.sendto(adif_payload.encode("utf-8"), (udp_host, udp_port))
            os.makedirs("logs", exist_ok=True)
            need_hdr = not os.path.exists(ADI_PATH)
            with open(ADI_PATH, "a", encoding="utf-8") as af:
                if need_hdr:
                    af.write("<ADIF_VER:5>3.1.4 <PROGRAMID:11>WaveDeck-OS <EOH>\n")
                af.write(adif_payload.splitlines()[-1] + "\n")
            log.info(f"Logged to QLog: {adif_payload.splitlines()[-1]}")

            await ws.send(json.dumps({
                "cmd": "PUBLISH",
                "event": "qlog.logged",
                "data": {"call": call, "adif": adif_payload.splitlines()[-1], "records": load_adi_records()},
            }))

async def run_forever(ws_url: str, udp_host: str, udp_port: int) -> None:
    while True:
        try:
            await run_plugin(ws_url, udp_host, udp_port)
        except Exception as e:
            log.warning(f"WaveDeck bus not ready ({e}), retrying in 1.5s...")
            await asyncio.sleep(1.5)

def main() -> None:
    ap = argparse.ArgumentParser(description="WaveDeck OS QLog UDP ADIF Logger")
    ap.add_argument("--ws", default="ws://127.0.0.1:8765", help="WaveDeck WebSocket bus URL")
    ap.add_argument("--host", default="127.0.0.1", help="QLog UDP host")
    ap.add_argument("--port", type=int, default=9876, help="QLog Generic ADIF UDP port")
    args = ap.parse_args()
    try:
        asyncio.run(run_forever(args.ws, args.host, args.port))
    except KeyboardInterrupt:
        log.info("QLog logger stopped.")

if __name__ == "__main__":
    main()
