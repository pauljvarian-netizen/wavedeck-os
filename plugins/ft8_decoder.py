#!/usr/bin/env python3
import os, sys
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")
"""WaveDeck OS Plugin ? Native FT8, FT4 & WSPR Decoder (cross-platform via sounddevice + jt9/wsprd)"""
import argparse, asyncio, datetime, json, logging, os, re, shutil, subprocess, tempfile, time, wave
from pathlib import Path
import numpy as np
import websockets

try:
    import sounddevice as sd
except Exception:
    sd = None

logging.basicConfig(level=logging.INFO, format="%(asctime)s [wsjt_decoder] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("wsjt_decoder")


def find_wsjt_binary(name: str) -> str:
    exe = f"{name}.exe" if os.name == "nt" else name
    found = shutil.which(exe) or shutil.which(name)
    if found:
        return found
    for base in ["C:/WSJT/wsjtx/bin", "C:/Program Files/WSJT/wsjtx/bin", "C:/Program Files (x86)/WSJT/wsjtx/bin", "/usr/bin", "/usr/local/bin"]:
        cand = Path(base) / exe
        if cand.exists():
            return str(cand)
    return exe
def find_codec_input_device(match: str = "USB AUDIO  CODEC"):
    if sd is None:
        return None
    target = " ".join(match.lower().split())
    try:
        devices = sd.query_devices()
        hostapis = sd.query_hostapis()
        best_idx = None
        for idx, dev in enumerate(devices):
            if dev.get("max_input_channels", 0) < 1:
                continue
            name_norm = " ".join(str(dev.get("name", "")).lower().split())
            if target in name_norm or "burr-brown" in name_norm:
                api_name = str(hostapis[dev["hostapi"]]["name"]).lower()
                if "mme" in api_name or "alsa" in api_name or "pulse" in api_name or "pipewire" in api_name:
                    return idx
                if best_idx is None:
                    best_idx = idx
        return best_idx
    except Exception:
        return None


def configure_pulse_source():
    if os.name == "nt":
        return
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


def record_wav_sd(wav_path: Path, seconds: float, dev_idx) -> bool:
    if sd is None:
        return False
    try:
        fs = 12000
        frames = int(seconds * fs)
        audio = sd.rec(frames, samplerate=fs, channels=1, dtype="int16", device=dev_idx)
        sd.wait()
        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(fs)
            wf.writeframes(audio.tobytes())
        return True
    except Exception as e:
        log.warning(f"sounddevice record failed: {e}")
        return False


async def decode_cycle(tmp_dir: Path, mode: str, jt9_bin: str, wsprd_bin: str, dev_idx) -> list:
    cycle = 7.5 if mode == "FT4" else (120.0 if mode == "WSPR" else 15.0)
    rec_sec = 6.5 if mode == "FT4" else (114.0 if mode == "WSPR" else 14.0)
    now = time.time()
    wait_sec = cycle - (now % cycle)
    if wait_sec < 0.35:
        wait_sec += cycle
    await asyncio.sleep(wait_sec)

    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%y%m%d_%H%M%S")
    wav = tmp_dir / f"{ts}.wav"

    recorded = False
    if os.name == 'nt' and sd is not None:
        recorded = await asyncio.to_thread(record_wav_sd, wav, rec_sec, dev_idx)
    if not recorded and os.name != "nt":
        proc = await asyncio.create_subprocess_exec(
            "arecord", "-D", "pulse", "-f", "S16_LE", "-r", "12000", "-c", "1", "-d", str(int(rec_sec)), "-q", str(wav),
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        await proc.wait()

    if not wav.exists() or wav.stat().st_size < 1000:
        return []

    spots = []
    if mode in ("FT8", "FT4"):
        flag = "--ft4" if mode == "FT4" else "--ft8"
        dp = await asyncio.create_subprocess_exec(
            jt9_bin, flag, "-d", "1", str(wav), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, cwd=str(tmp_dir), creationflags=(subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0))
        out, _ = await dp.communicate()
        for ln in out.decode("utf-8", errors="ignore").splitlines():
            m = re.match(r"^\d{6}\s+([+-]?\d+)\s+[+-]?\d+\.\d+\s+(\d+)\s+[~+]\s+(.+)$", ln.strip())
            if m:
                snr, df, msg = int(m.group(1)), int(m.group(2)), m.group(3).strip()
                spots.append({"call": extract_call(msg), "snr": snr, "delta_hz": df, "msg": msg, "mode": mode})
    elif mode == "WSPR" and wsprd_bin:
        dp = await asyncio.create_subprocess_exec(
            wsprd_bin, "-a", str(tmp_dir), str(wav), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, cwd=str(tmp_dir), creationflags=(subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0))
        out, _ = await dp.communicate()
        for ln in out.decode("utf-8", errors="ignore").splitlines():
            p = ln.strip().split()
            if len(p) >= 6 and p[0].isdigit():
                try:
                    spots.append({"call": p[5], "snr": int(float(p[1])), "delta_hz": 1500, "rf_hz_abs": int(float(p[3]) * 1e6), "msg": " ".join(p[5:]), "mode": "WSPR"})
                except ValueError:
                    pass
    wav.unlink(missing_ok=True)
    return spots


async def run_plugin(ws_url: str, jt9_bin: str):
    configure_pulse_source()
    dev_idx = find_codec_input_device()
    if dev_idx is not None and sd is not None:
        log.info(f"Using audio input '{sd.query_devices(dev_idx)['name']}' (device #{dev_idx})")
    else:
        log.warning("USB AUDIO CODEC input not found via sounddevice; using system default")
    wsprd_bin = find_wsjt_binary("wsprd")
    log.info(f"Using jt9 binary: {jt9_bin}")
    dial_hz, active_mode, is_tx = 14_074_000, "FT8", False
    tmp_dir = Path("tmp_wsjt").resolve()
    tmp_dir.mkdir(parents=True, exist_ok=True)
    if True:
        async with websockets.connect(ws_url) as ws:
            log.info(f"Connected to {ws_url} -- native FT8/FT4/WSPR decoder active")

            async def bus_loop():
                nonlocal dial_hz, active_mode, is_tx
                async for raw in ws:
                    if not isinstance(raw, str):
                        continue
                    ev = json.loads(raw)
                    if ev.get("event") == "modem.tx_state":
                        is_tx = bool((ev.get("data") or {}).get("tx", False))
                    if ev.get("event") == "rig.state":
                        dial_hz = int(ev.get("data", {}).get("freq_hz", dial_hz))
                    elif ev.get("event") == "modem.mode":
                        m = str(ev.get("data", {}).get("mode", "")).upper()
                        if m in ("FT8", "FT4", "WSPR", "JS8", "CW", "BPSK31", "RTTY", "SSTV"):
                            active_mode = m

            async def dec_loop():
                while True:
                    cur = active_mode
                    if cur not in ("FT8", "FT4", "WSPR"):
                        await asyncio.sleep(0.5)
                        continue
                    if is_tx:
                        await asyncio.sleep(0.5)
                        continue
                    spots = await decode_cycle(tmp_dir, cur, jt9_bin, wsprd_bin, dev_idx)
                    if spots:
                        log.info(f"[{cur}] Decoded {len(spots)} signals on {dial_hz/1e6:.3f} MHz")
                    for sp in spots:
                        rf_hz = sp.get("rf_hz_abs") or (dial_hz + sp["delta_hz"])
                        await ws.send(json.dumps({"cmd": "PUBLISH", "event": "spot.rf",
                            "data": {"call": sp["call"], "freq_hz": rf_hz, "snr": sp["snr"], "text": f"{cur}: {sp['msg']}", "ts": time.time()}}))
                        await ws.send(json.dumps({"cmd": "PUBLISH", "event": "modem.decode",
                            "data": {"protocol": cur, "text": f"[{cur} | {sp['snr']:+d} dB | {sp['delta_hz']} Hz] {sp['msg']}\n"}}))

            await asyncio.gather(bus_loop(), dec_loop())


async def run_forever(ws_url: str, jt9_bin: str):
    while True:
        try:
            await run_plugin(ws_url, jt9_bin)
        except Exception as e:
            log.warning(f"Retrying in 1.5s ({e})...")
            await asyncio.sleep(1.5)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ws", default="ws://127.0.0.1:8765")
    ap.add_argument("--jt9", default=find_wsjt_binary("jt9"))
    try:
        asyncio.run(run_forever(ap.parse_args().ws, ap.parse_args().jt9))
    except KeyboardInterrupt:
        pass
