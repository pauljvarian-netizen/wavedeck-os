#!/usr/bin/env python3
"""WaveDeck OS Plugin — Native FT8, FT4 & WSPR Decoder (via headless jt9 / wsprd)"""
import argparse, asyncio, datetime, json, logging, re, shutil, subprocess, tempfile, time
from pathlib import Path
import websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s [wsjt_decoder] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("wsjt_decoder")

def configure_pulse_source():
    try:
        out = subprocess.check_output(["pactl", "list", "short", "sources"], text=True, stderr=subprocess.DEVNULL)
        for line in out.splitlines():
            if ("usb-Burr-Brown" in line or "USB_AUDIO" in line or "CODEC" in line) and ".monitor" not in line:
                subprocess.run(["pactl", "set-default-source", line.split()[1]], stderr=subprocess.DEVNULL)
                return
    except Exception:
        pass

def extract_call(text):
    for tok in reversed(text.split()):
        c = tok.strip("<>")
        if re.match(r"^[A-Z0-9]{1,3}[0-9][A-Z0-9]{1,4}(/[A-Z0-9]+)?$", c) and not re.match(r"^[A-R]{2}[0-9]{2}$", c):
            return c
    return "DX"

async def decode_cycle(tmp_dir: Path, mode: str, jt9_bin: str, wsprd_bin: str) -> list:
    cycle = 7.5 if mode == "FT4" else (120.0 if mode == "WSPR" else 15.0)
    rec_sec = "6" if mode == "FT4" else ("114" if mode == "WSPR" else "13")
    now = time.time()
    wait_sec = cycle - (now % cycle)
    if wait_sec < 0.35: wait_sec += cycle
    await asyncio.sleep(wait_sec)

    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%y%m%d_%H%M%S")
    wav = tmp_dir / f"{ts}.wav"
    proc = await asyncio.create_subprocess_exec(
        "arecord", "-D", "pulse", "-f", "S16_LE", "-r", "12000", "-c", "1", "-d", rec_sec, "-q", str(wav),
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    await proc.wait()
    if not wav.exists() or wav.stat().st_size < 1000: return []

    spots = []
    if mode in ("FT8", "FT4"):
        flag = "--ft4" if mode == "FT4" else "--ft8"
        dp = await asyncio.create_subprocess_exec(
            jt9_bin, flag, "-d", "1", str(wav), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, cwd=str(tmp_dir))
        out, _ = await dp.communicate()
        for ln in out.decode("utf-8", errors="ignore").splitlines():
            m = re.match(r"^\d{6}\s+([+-]?\d+)\s+[+-]?\d+\.\d+\s+(\d+)\s+[~+]\s+(.+)$", ln.strip())
            if m:
                snr, hz, txt = int(m.group(1)), int(m.group(2)), m.group(3).strip()
                spots.append({"snr": snr, "delta_hz": hz, "text": txt, "call": extract_call(txt)})
    elif mode == "WSPR" and wsprd_bin:
        dp = await asyncio.create_subprocess_exec(
            wsprd_bin, "-a", str(tmp_dir), str(wav), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, cwd=str(tmp_dir))
        out, _ = await dp.communicate()
        for ln in out.decode("utf-8", errors="ignore").splitlines():
            # wsprd: "1630 -22  0.4 14.097102  0  K1JT FN20 37"
            m = re.match(r"^\d{4}\s+([+-]?\d+)\s+[+-]?\d+\.\d+\s+(\d+\.\d+)\s+[+-]?\d+\s+(.+)$", ln.strip())
            if m:
                snr, rf_mhz, txt = int(m.group(1)), float(m.group(2)), m.group(3).strip()
                spots.append({"snr": snr, "rf_hz_abs": round(rf_mhz * 1e6), "delta_hz": 1500, "text": txt, "call": txt.split()[0]})
    wav.unlink(missing_ok=True)
    return spots

async def run_plugin(ws_url: str, jt9_bin: str):
    configure_pulse_source()
    wsprd_bin = shutil.which("wsprd") or "/usr/bin/wsprd"
    dial_hz, active_mode, is_tx = 14_074_000, "FT8", False
    tmp_dir = Path(tempfile.mkdtemp(prefix="wavedeck_wsjt_"))

    async with websockets.connect(ws_url) as ws:
        log.info(f"Connected to {ws_url} — Native FT8 / FT4 / WSPR engine ready")
        async def bus_loop():
            nonlocal dial_hz, active_mode, is_tx
            async for raw in ws:
                if not isinstance(raw, str): continue
                ev = json.loads(raw); en = ev.get("event", ""); ed = ev.get("data") or {}
                if en == "rig.state": dial_hz = int(ed.get("freq_hz", dial_hz))
                elif en == "modem.tx_state": is_tx = bool(ed.get("tx", False))
                elif en == "modem.wsjt_mode":
                    active_mode = str(ed.get("mode", "FT8")).upper()
                    log.info(f"WSJT decoder mode -> {active_mode}")

        async def dec_loop():
            while True:
                if active_mode == "OFF":
                    await asyncio.sleep(0.4); continue
                cur = active_mode
                if is_tx: await asyncio.sleep(0.5); continue
                spots = await decode_cycle(tmp_dir, cur, jt9_bin, wsprd_bin)
                if spots: log.info(f"[{cur}] Decoded {len(spots)} signals on {dial_hz/1e6:.3f} MHz")
                for sp in spots:
                    rf_hz = sp.get("rf_hz_abs") or (dial_hz + sp["delta_hz"])
                    await ws.send(json.dumps({"cmd": "PUBLISH", "event": "spot.rf",
                        "data": {"call": sp["call"], "freq_hz": rf_hz, "snr": sp["snr"], "text": f"{cur}: {sp['text']}", "ts": time.time()}}))
                    await ws.send(json.dumps({"cmd": "PUBLISH", "event": "modem.decode",
                        "data": {"protocol": cur, "text": f"[{cur} | {sp['snr']:+d} dB | {sp['delta_hz']} Hz] {sp['text']}\n"}}))

        await asyncio.gather(bus_loop(), dec_loop())

async def run_forever(ws_url: str, jt9_bin: str):
    while True:
        try: await run_plugin(ws_url, jt9_bin)
        except Exception as e: log.warning(f"Retrying in 1.5s ({e})..."); await asyncio.sleep(1.5)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ws", default="ws://127.0.0.1:8765")
    ap.add_argument("--jt9", default="/usr/bin/jt9")
    try: asyncio.run(run_forever(ap.parse_args().ws, ap.parse_args().jt9))
    except KeyboardInterrupt: pass
