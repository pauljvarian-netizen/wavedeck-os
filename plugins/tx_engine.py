#!/usr/bin/env python3
import os, sys
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")
"""WaveDeck OS Plugin — Unified TX Engine (CAT CW Keyer, BPSK31, RTTY & JS8)"""
import argparse, asyncio, json, logging, subprocess, sys, time
from pathlib import Path
import numpy as np
import websockets

sys.path.insert(0, str(Path(__file__).parent))
from psk_rtty_decoder import VARICODE, BAUDOT_LTRS, BAUDOT_FIGS
from cw_decoder import MORSE_TABLE
INV_MORSE = {v: k for k, v in MORSE_TABLE.items()}

logging.basicConfig(level=logging.INFO, format="%(asctime)s [tx_engine] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("tx_engine")
FS = 8000
INV_VARI = {v: k for k, v in VARICODE.items()}

import shutil
try:
    import sounddevice as sd
except Exception:
    sd = None

def find_ft8code_bin() -> str:
    exe = "ft8code.exe" if os.name == "nt" else "ft8code"
    found = shutil.which(exe) or shutil.which("ft8code")
    if found:
        return found
    for base in ["C:/WSJT/wsjtx/bin", "C:/Program Files/WSJT/wsjtx/bin", "C:/Program Files (x86)/WSJT/wsjtx/bin", "/usr/bin", "/usr/local/bin"]:
        cand = Path(base) / exe
        if cand.exists():
            return str(cand)
    return exe

def find_codec_output_device(match: str = "USB AUDIO  CODEC"):
    if sd is None:
        return None
    target = " ".join(match.lower().split())
    try:
        devices = sd.query_devices()
        hostapis = sd.query_hostapis()
        best_idx = None
        for idx, dev in enumerate(devices):
            if dev.get("max_output_channels", 0) < 1:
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

def configure_pulse_sink():
    try:
        cards = subprocess.check_output(["pactl", "list", "short", "cards"], text=True, stderr=subprocess.DEVNULL)
        for line in cards.splitlines():
            if "BurrBrown" in line or "Burr-Brown" in line or "USB_AUDIO" in line or "CODEC" in line:
                card = line.split()[1]
                for prof in ("output:analog-stereo+input:analog-stereo", "output:analog-stereo+input:mono-fallback", "output:analog-stereo"):
                    if subprocess.run(["pactl", "set-card-profile", card, prof], stderr=subprocess.DEVNULL).returncode == 0:
                        break
        out = subprocess.check_output(["pactl", "list", "short", "sinks"], text=True, stderr=subprocess.DEVNULL)
        for line in out.splitlines():
            if "BurrBrown" in line or "usb-Burr-Brown" in line or "USB_AUDIO" in line or "CODEC" in line:
                sink = line.split()[1]
                subprocess.run(["pactl", "set-default-sink", sink], stderr=subprocess.DEVNULL)
                subprocess.run(["pactl", "set-sink-mute", sink, "0"], stderr=subprocess.DEVNULL)
                subprocess.run(["pactl", "set-sink-volume", sink, "100%"], stderr=subprocess.DEVNULL)
                return
    except Exception:
        pass

def synth_ft8(text: str, base_hz: float = 1500.0, tx_gain: float = 0.12) -> np.ndarray:
    out = subprocess.check_output([find_ft8code_bin(), text.upper()], text=True, stderr=subprocess.DEVNULL, creationflags=(subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0))
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    tones_str = "".join(lines[-1].split())
    if len(tones_str) != 79 or not tones_str.isdigit():
        raise ValueError(f"Invalid ft8code symbols: {tones_str}")
    tones = np.array([int(c) for c in tones_str], dtype=np.float64)
    sps = 1920  # 12000 Hz / 6.25 baud = 1920 samples/symbol (12.64s total)
    fs_ft8 = 12000.0
    freq_seq = np.repeat(base_hz + tones * 6.25, sps)
    k_len = 385
    t_k = np.linspace(-1.5, 1.5, k_len)
    gauss = np.exp(-0.5 * (t_k / 0.35) ** 2); gauss /= np.sum(gauss)
    padded = np.pad(freq_seq, k_len // 2, mode="edge")
    freq_smooth = np.convolve(padded, gauss, mode="valid")[:len(freq_seq)]
    phase = np.cumsum(2.0 * np.pi * freq_smooth / fs_ft8)
    sig12 = tx_gain * np.sin(phase)
    ramp = int(fs_ft8 * 0.015)
    win = 0.5 * (1.0 - np.cos(np.pi * np.arange(ramp) / ramp))
    sig12[:ramp] *= win; sig12[-ramp:] *= win[::-1]
    t12 = np.arange(len(sig12)) / fs_ft8
    t8 = np.arange(int(len(sig12) * (FS / fs_ft8))) / float(FS)
    return np.interp(t8, t12, sig12).astype(np.float32)

def synth_cw(text: str, hz: float = 700.0, wpm: int = 20, tx_gain: float = 0.12) -> np.ndarray:
    dit = int(FS * (1.2 / wpm))
    ramp = int(FS * 0.005)
    win = 0.5 * (1.0 - np.cos(np.pi * np.arange(ramp) / max(1, ramp)))
    segs = [np.zeros(int(FS * 0.12))]
    for ch in text.upper():
        if ch == " ":
            segs.append(np.zeros(dit * 4))
            continue
        code = INV_MORSE.get(ch, "")
        for sym in code:
            dur = dit if sym == "." else dit * 3
            env = np.ones(dur)
            if len(env) > 2 * ramp:
                env[:ramp] *= win
                env[-ramp:] *= win[::-1]
            segs.append(env)
            segs.append(np.zeros(dit))
        segs.append(np.zeros(dit * 2))
    segs.append(np.zeros(int(FS * 0.15)))
    e = np.concatenate(segs)
    return (tx_gain * e * np.sin(2.0 * np.pi * hz * np.arange(len(e)) / FS)).astype(np.float32)

def synth_bpsk31(text: str, hz: float, tx_gain: float = 0.25) -> np.ndarray:
    sps = int(FS / 31.25)  # 256 samples/symbol
    bits = "0" * 24 + "".join(INV_VARI[c] + "00" for c in text if c in INV_VARI) + "1" * 16
    phase, segs = 1.0, []
    for b in bits:
        if b == "0":
            segs.append(phase * np.cos(np.pi * np.arange(sps) / sps))
            phase = -phase
        else:
            segs.append(np.full(sps, phase))
    bb = np.concatenate(segs)
    return (tx_gain * bb * np.cos(2 * np.pi * hz * np.arange(len(bb)) / FS)).astype(np.float32)

def synth_rtty(text: str, hz: float, tx_gain: float = 0.25) -> np.ndarray:
    spb = int(round(FS / 45.45))  # 176 samples/bit
    freqs = [hz + 85.0] * 1600
    figs = False
    for ch in text.upper():
        if ch in BAUDOT_LTRS and ch != " ":
            if figs:
                for b in tuple((0, 1, 1, 1, 1, 1, 1, 1)): freqs.extend([hz + 85.0 if b else hz - 85.0] * spb)
                figs = False
            idx = BAUDOT_LTRS.index(ch)
        elif ch in BAUDOT_FIGS and ch != " ":
            if not figs:
                for b in tuple((0, 1, 1, 0, 1, 1, 1, 1)): freqs.extend([hz + 85.0 if b else hz - 85.0] * spb)
                figs = True
            idx = BAUDOT_FIGS.index(ch)
        else:
            idx = 4
        for b in [0] + [(idx >> i) & 1 for i in range(5)] + list((1, 1)):
            freqs.extend([hz + 85.0 if b else hz - 85.0] * spb)
    freqs.extend([hz + 85.0] * 800)
    ph = np.cumsum(2 * np.pi * np.array(freqs) / FS)
    return (tx_gain * np.sin(ph)).astype(np.float32)

def _play_sd_blocking(samples_8k: np.ndarray, dev_idx, abort_ev: asyncio.Event):
    up48 = np.repeat(samples_8k.astype(np.float32), 6)
    block = 2400  # 50 ms chunks @ 48 kHz
    with sd.OutputStream(device=dev_idx, samplerate=48000, channels=1, dtype="float32") as stream:
        for i in range(0, len(up48), block):
            if abort_ev.is_set():
                break
            stream.write(up48[i:i+block].reshape(-1, 1))

async def play_audio_tx(ws, samples: np.ndarray, abort_ev: asyncio.Event):
    if os.name == "nt" and sd is not None:
        dev_idx = find_codec_output_device()
        await ws.send(json.dumps({"cmd": "PUBLISH", "event": "modem.tx_state", "data": {"tx": True}}))
        await ws.send(json.dumps({"cmd": "PTT", "tx": True}))
        await asyncio.sleep(0.08)
        try:
            await asyncio.to_thread(_play_sd_blocking, samples, dev_idx, abort_ev)
        finally:
            await asyncio.sleep(0.05)
            await ws.send(json.dumps({"cmd": "PTT", "tx": False}))
            await asyncio.sleep(0.25)
            await ws.send(json.dumps({"cmd": "PUBLISH", "event": "modem.tx_state", "data": {"tx": False}}))
        return
    configure_pulse_sink()
    pcm = np.clip(samples * 32767.0, -32768, 32767).astype(np.int16).tobytes()
    await ws.send(json.dumps({"cmd": "PUBLISH", "event": "modem.tx_state", "data": {"tx": True}}))
    await ws.send(json.dumps({"cmd": "PTT", "tx": True}))
    await asyncio.sleep(0.08)
    proc = await asyncio.create_subprocess_exec(
        "paplay", "--raw", "--format=s16le", f"--rate={FS}", "--channels=1",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    try:
        proc.stdin.write(pcm)
        await proc.stdin.drain()
        proc.stdin.close()
        wait_task = asyncio.create_task(proc.wait())
        abort_task = asyncio.create_task(abort_ev.wait())
        done, _ = await asyncio.wait({wait_task, abort_task}, return_when=asyncio.FIRST_COMPLETED)
        if abort_task in done and proc.returncode is None:
            proc.kill()
            await proc.wait()
    finally:
        await asyncio.sleep(0.05)
        await ws.send(json.dumps({"cmd": "PTT", "tx": False}))
        await asyncio.sleep(0.25)
        await ws.send(json.dumps({"cmd": "PUBLISH", "event": "modem.tx_state", "data": {"tx": False}}))

HAM_BANDS = [
    (1_800_200, 1_999_800), (3_500_200, 3_999_800), (5_330_500, 5_404_800),
    (7_000_200, 7_299_800), (10_100_200, 10_149_800), (14_000_200, 14_349_800),
    (18_068_200, 18_167_800), (21_000_200, 21_449_800), (24_890_200, 24_989_800),
    (28_000_200, 29_699_800), (50_000_200, 53_999_800), (144_000_200, 147_999_800),
]

def _in_band(rf_hz: float) -> bool:
    return any(lo <= rf_hz <= hi for lo, hi in HAM_BANDS)

HAM_BANDS = [
    (1_800_200, 1_999_800), (3_500_200, 3_999_800), (5_330_500, 5_404_800),
    (7_000_200, 7_299_800), (10_100_200, 10_149_800), (14_000_200, 14_349_800),
    (18_068_200, 18_167_800), (21_000_200, 21_449_800), (24_890_200, 24_989_800),
    (28_000_200, 29_699_800), (50_000_200, 53_999_800), (144_000_200, 147_999_800),
]
_in_band = lambda rf_hz: any(lo <= rf_hz <= hi for lo, hi in HAM_BANDS)

async def run_plugin(ws_url: str):
    tx_hz, abort_ev, tx_task = 1500.0, asyncio.Event(), None
    dial_hz, alc_trim, is_tx = 14_074_000.0, 1.0, False
    dial_hz, alc_trim, is_tx = 14_074_000.0, 1.0, False
    async with websockets.connect(ws_url) as ws:
        log.info(f"Connected to {ws_url} — Unified TX Engine ready (CW / PSK31 / RTTY / JS8)")
        async for raw in ws:
            if not isinstance(raw, str): continue
            ev = json.loads(raw); en = ev.get("event", ""); ed = ev.get("data") or {}
            if en == "rig.state":
                dial_hz = float(ed.get("freq_hz", dial_hz))
                is_tx = bool(ed.get("tx", is_tx))
                alc = float((ed.get("meters") or {}).get("alc", 0))
                if is_tx and alc > 35:
                    alc_trim = max(0.50, round(alc_trim * 0.92, 3))
            if en == "modem.tx_offset":
                tx_hz = float(ed.get("hz", tx_hz))
                gain = max(0.0005, min(0.90, float(ed.get("gain", 0.12))))
            elif en == "modem.tx_abort":
                abort_ev.set()
                await ws.send(json.dumps({"cmd": "RIG_ACTION", "action": "cw_abort"}))
                await ws.send(json.dumps({"cmd": "PTT", "tx": False}))
                log.warning("TX ABORTED by operator")
            elif en == "modem.tx":
                mode = str(ed.get("mode", "CW")).upper()
                text = str(ed.get("text", "")).strip()
                gain = max(0.0005, min(0.90, float(ed.get("gain", 0.12)) * alc_trim))
                hz = float(ed.get("hz", tx_hz))
                if not text: continue
                if not _in_band(dial_hz + hz):
                    msg_warn = f"[TX GUARD] Blocked out-of-band TX at {(dial_hz + hz)/1e6:.5f} MHz"
                    log.warning(msg_warn)
                    await ws.send(json.dumps({"cmd": "PUBLISH", "event": "modem.decode", "data": {"protocol": mode, "text": f"\n{msg_warn}\n"}}))
                    continue
                await ws.send(json.dumps({"cmd": "PUBLISH", "event": "modem.decode", "data": {"protocol": mode, "text": f"\n[{mode} TX] {text}\n"}}))
                if mode == "JS8":
                    await ws.send(json.dumps({"cmd": "PUBLISH", "event": "js8.tx", "data": {"text": text}}))
                elif mode == "CW":
                    if tx_task and not tx_task.done(): continue
                    abort_ev.clear()
                    async def cw_tx_seq(msg_txt=text, tone_hz=hz, drv=gain):
                        await ws.send(json.dumps({"cmd": "SET_MODE", "mode": "DATA-U"}))
                        await asyncio.sleep(0.15)
                        try:
                            await play_audio_tx(ws, synth_cw(msg_txt, tone_hz, 20, drv), abort_ev)
                        finally:
                            await asyncio.sleep(0.1)
                            await ws.send(json.dumps({"cmd": "SET_MODE", "mode": "CW-U"}))
                            await asyncio.sleep(0.35)
                            await ws.send(json.dumps({"cmd": "PUBLISH", "event": "modem.tx_state", "data": {"tx": False}}))
                    tx_task = asyncio.create_task(cw_tx_seq())
                elif mode == "FT8":
                    if tx_task and not tx_task.done():
                        abort_ev.set()
                        try: await asyncio.wait_for(tx_task, timeout=0.6)
                        except Exception: pass
                    abort_ev.clear()
                    cycles = int(ed.get("repeat", 5))
                    parity = str(ed.get("parity", "")).lower()
                    async def ft8_tx_seq(msg_txt=text, tone_hz=hz, max_c=cycles, drv=gain, par=parity):
                        wav = synth_ft8(msg_txt, tone_hz, drv)
                        for c in range(1, max_c + 1):
                            now = time.time()
                            rem = now % 15.0
                            slot_idx = int(now // 15)
                            want_odd = 1 if par == "odd" else (0 if par == "even" else None)
                            if want_odd is not None and (slot_idx % 2) != want_odd:
                                wait_s = (15.0 - rem) + 15.0
                            elif c == 1 and rem <= 1.2 and (want_odd is None or (slot_idx % 2) == want_odd):
                                wait_s = 0.05
                            else:
                                wait_s = (15.0 - rem) + (15.0 if (want_odd is not None and ((slot_idx + 1) % 2) != want_odd) else 0.0)
                            await ws.send(json.dumps({"cmd": "PUBLISH", "event": "modem.decode",
                                "data": {"protocol": "FT8", "text": f"[FT8 {c}/{max_c}] Armed for UTC slot in {wait_s:.1f}s: {msg_txt}\n"}}))
                            try:
                                await asyncio.wait_for(abort_ev.wait(), timeout=max(0.05, wait_s - 0.18))
                                return
                            except asyncio.TimeoutError:
                                pass
                            await play_audio_tx(ws, wav, abort_ev)
                            if abort_ev.is_set() or c == max_c:
                                break
                            # Wait through the opposite 15s RX slot before repeating
                            try:
                                await asyncio.wait_for(abort_ev.wait(), timeout=15.0)
                                return
                            except asyncio.TimeoutError:
                                pass
                    tx_task = asyncio.create_task(ft8_tx_seq())
                elif mode in ("PSK31", "RTTY"):
                    if tx_task and not tx_task.done(): continue
                    abort_ev.clear()
                    wav = synth_bpsk31(text, hz, gain) if mode == "PSK31" else synth_rtty(text, hz, gain)
                    tx_task = asyncio.create_task(play_audio_tx(ws, wav, abort_ev))

async def run_forever(ws_url: str):
    while True:
        try: await run_plugin(ws_url)
        except Exception as e: log.warning(f"Retrying in 1.5s ({e})..."); await asyncio.sleep(1.5)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ws", default="ws://127.0.0.1:8765")
    try: asyncio.run(run_forever(ap.parse_args().ws))
    except KeyboardInterrupt: pass
