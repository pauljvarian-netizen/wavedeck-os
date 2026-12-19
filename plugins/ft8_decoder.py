#!/usr/bin/env python3
"""WaveDeck OS Plugin — Standalone Native FT8 Decoder (via headless jt9)"""

import argparse
import asyncio
import datetime
import json
import logging
import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Optional

import websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s [ft8_decoder] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("ft8_decoder")

def find_rig_alsa_device(match_str: str = "USB AUDIO  CODEC") -> str:
    # Prefer shared PulseAudio/PipeWire capture so audio_engine, ft8, cw, and psk/rtty never lock plughw
    try:
        src_out = subprocess.check_output(["pactl", "list", "short", "sources"], text=True, stderr=subprocess.DEVNULL)
        for line in src_out.splitlines():
            if "usb-Burr-Brown" in line or "USB_AUDIO" in line or "CODEC" in line:
                if ".monitor" not in line:
                    src_name = line.split()[1]
                    subprocess.run(["pactl", "set-default-source", src_name], stderr=subprocess.DEVNULL)
                    return "pulse"
    except Exception:
        pass
    return "default"

def extract_callsign(msg_text: str) -> str:
    tokens = msg_text.split()
    for tok in reversed(tokens):
        clean = tok.strip("<>")
        if re.match(r"^[A-Z0-9]{1,3}[0-9][A-Z0-9]{1,4}(/[A-Z0-9]+)?$", clean) and not re.match(r"^[A-R]{2}[0-9]{2}$", clean):
            return clean
    return tokens[0] if tokens else "DX"

def parse_jt9_line(line: str) -> Optional[dict]:
    # jt9 output: "203045 -12  0.2 1450 ~  CQ K4ABC EM64"
    m = re.match(r"^\d{6}\s+([+-]?\d+)\s+[+-]?\d+\.\d+\s+(\d+)\s+~\s+(.+)$", line.strip())
    if not m:
        return None
    snr, delta_hz, text = int(m.group(1)), int(m.group(2)), m.group(3).strip()
    return {"snr": snr, "delta_hz": delta_hz, "text": text, "call": extract_callsign(text)}

async def capture_and_decode(tmp_dir: Path, jt9_bin: str, alsa_dev: str, slot_ts: str) -> list:
    wav_path = tmp_dir / f"{slot_ts}.wav"
    if wav_path.exists():
        wav_path.unlink()

    rec_cmd = ["arecord", "-D", alsa_dev, "-f", "S16_LE", "-r", "12000", "-c", "1", "-d", "14", "-q", str(wav_path)]
    proc = await asyncio.create_subprocess_exec(*rec_cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    await proc.wait()

    if not wav_path.exists() or wav_path.stat().st_size < 1000:
        return []

    dec_cmd = [jt9_bin, "--ft8", "-d", "2", str(wav_path)]
    dec_proc = await asyncio.create_subprocess_exec(*dec_cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, cwd=str(tmp_dir))
    stdout, _ = await dec_proc.communicate()
    wav_path.unlink(missing_ok=True)

    results = []
    for line in stdout.decode("utf-8", errors="ignore").splitlines():
        parsed = parse_jt9_line(line)
        if parsed:
            results.append(parsed)
    return results

async def run_plugin(ws_url: str, jt9_bin: str) -> None:
    alsa_dev = find_rig_alsa_device("USB AUDIO  CODEC")
    dial_hz = 14_074_000
    tmp_dir = Path(tempfile.mkdtemp(prefix="wavedeck_ft8_"))

    async with websockets.connect(ws_url) as ws:
        log.info(f"Connected to {ws_url} — native FT8 decoder capturing {alsa_dev} via {jt9_bin}")

        async def listen_state():
            nonlocal dial_hz
            async for msg in ws:
                if isinstance(msg, str):
                    ev = json.loads(msg)
                    if ev.get("event") == "rig.state":
                        dial_hz = int(ev.get("data", {}).get("freq_hz", dial_hz))

        listener = asyncio.create_task(listen_state())
        try:
            while True:
                now = time.time()
                wait_sec = 15.0 - (now % 15.0)
                if wait_sec < 0.25:
                    wait_sec += 15.0
                await asyncio.sleep(wait_sec)

                slot_ts = datetime.datetime.now(datetime.timezone.utc).strftime("%y%m%d_%H%M%S")
                spots = await capture_and_decode(tmp_dir, jt9_bin, alsa_dev, slot_ts)
                if spots:
                    log.info(f"[{slot_ts}Z] Decoded {len(spots)} FT8 signals on {dial_hz/1e6:.3f} MHz")
                for sp in spots:
                    rf_hz = dial_hz + sp["delta_hz"]
                    await ws.send(json.dumps({
                        "cmd": "PUBLISH",
                        "event": "spot.rf",
                        "data": {"call": sp["call"], "freq_hz": rf_hz, "snr": sp["snr"], "text": sp["text"], "ts": time.time()},
                    }))
                    await ws.send(json.dumps({
                        "cmd": "PUBLISH",
                        "event": "modem.decode",
                        "data": {"protocol": "FT8", "text": f"[{sp['snr']:+d} dB | {sp['delta_hz']} Hz] {sp['text']}\n"},
                    }))
        finally:
            listener.cancel()

async def run_forever(ws_url: str, jt9_bin: str) -> None:
    while True:
        try:
            await run_plugin(ws_url, jt9_bin)
        except Exception as e:
            log.warning(f"Bus not ready ({e}), retrying in 1.5s...")
            await asyncio.sleep(1.5)

def main() -> None:
    ap = argparse.ArgumentParser(description="WaveDeck OS Native FT8 Decoder Plugin")
    ap.add_argument("--ws", default="ws://127.0.0.1:8765", help="WaveDeck WebSocket bus URL")
    ap.add_argument("--jt9", default="/usr/bin/jt9", help="Path to jt9 binary")
    args = ap.parse_args()
    try:
        asyncio.run(run_forever(args.ws, args.jt9))
    except KeyboardInterrupt:
        log.info("FT8 decoder plugin stopped.")

if __name__ == "__main__":
    main()
