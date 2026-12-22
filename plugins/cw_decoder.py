#!/usr/bin/env python3
import os, sys
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")
"""WaveDeck OS Plugin — High-Resolution Goertzel CW (Morse) Decoder"""
import argparse, asyncio, json, logging, subprocess
import numpy as np
import websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s [cw_decoder] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("cw_decoder")
SAMPLE_RATE = 8000

MORSE_TABLE = {
    ".-": "A", "-...": "B", "-.-.": "C", "-..": "D", ".": "E", "..-.": "F",
    "--.": "G", "....": "H", "..": "I", ".---": "J", "-.-": "K", ".-..": "L",
    "--": "M", "-.": "N", "---": "O", ".--.": "P", "--.-": "Q", ".-.": "R",
    "...": "S", "-": "T", "..-": "U", "...-": "V", ".--": "W", "-..-": "X",
    "-.--": "Y", "--..": "Z", "-----": "0", ".----": "1", "..---": "2",
    "...--": "3", "....-": "4", ".....": "5", "-....": "6", "--...": "7",
    "---..": "8", "----.": "9", ".-.-.-": ".", "--..--": ",", "..--..": "?",
    "-..-.": "/", "-...-": "=", ".-.-.": "+", "...-.-": "<SK>", "-...-.-": "<BK>",
}

class GoertzelCWDecoder:
    """4 ms (250 Hz) sample-accurate Goertzel envelope + adaptive WPM Morse decoder."""
    def __init__(self, target_hz: float = 700.0):
        self.target_hz = target_hz
        self.env_hist = []
        self.tone_on = False
        self.sim_time = 0.0
        self.last_edge = 0.0
        self.dit_sec = 0.060
        self.symbols = ""
        self.char_flushed = True
        self.word_flushed = True

    def process_block(self, samples: np.ndarray) -> str:
        step = 32
        dt = step / SAMPLE_RATE
        out = []
        t_vec = np.arange(step, dtype=np.float64) / SAMPLE_RATE
        kernel = np.exp(-2j * np.pi * self.target_hz * t_vec)

        for i in range(0, len(samples) - step + 1, step):
            self.sim_time += dt
            mag = float(abs(np.dot(samples[i : i + step], kernel))) / step
            self.env_hist.append(mag)
            if len(self.env_hist) > 400:
                self.env_hist.pop(0)

            lo = float(np.percentile(self.env_hist, 20))
            hi = float(np.percentile(self.env_hist, 92))
            if len(self.env_hist) > 15 and hi < lo * 2.2:
                continue  # No CW carrier present above noise
            thresh = lo + (0.38 if self.tone_on else 0.52) * (hi - lo)
            is_on = mag > thresh

            if is_on != self.tone_on:
                dur = self.sim_time - self.last_edge
                if dur < 0.016:
                    continue
                self.last_edge = self.sim_time
                self.tone_on = is_on
                if not is_on:
                    if dur < self.dit_sec * 2.0:
                        self.symbols += "."
                        self.dit_sec = 0.85 * self.dit_sec + 0.15 * max(0.032, min(0.13, dur))
                    else:
                        self.symbols += "-"
                        self.dit_sec = 0.88 * self.dit_sec + 0.12 * max(0.032, min(0.13, dur / 3.0))
                    self.char_flushed = False
                    self.word_flushed = False
            elif not self.tone_on:
                gap = self.sim_time - self.last_edge
                if not self.char_flushed and self.symbols and gap >= self.dit_sec * 2.2:
                    out.append(MORSE_TABLE.get(self.symbols, "?"))
                    self.symbols = ""
                    self.char_flushed = True
                elif self.char_flushed and not self.word_flushed and gap >= self.dit_sec * 5.5:
                    self.word_flushed = True
                    out.append(" ")
        return "".join(out)

def configure_pulse_source():
    try:
        out = subprocess.check_output(["pactl", "list", "short", "sources"], text=True, stderr=subprocess.DEVNULL)
        for line in out.splitlines():
            if ("usb-Burr-Brown" in line or "USB_AUDIO" in line or "CODEC" in line) and ".monitor" not in line:
                subprocess.run(["pactl", "set-default-source", line.split()[1]], stderr=subprocess.DEVNULL)
                return
    except Exception:
        pass

async def run_plugin(ws_url: str, default_hz: float) -> None:
    configure_pulse_source()
    decoder = GoertzelCWDecoder(target_hz=default_hz)
    is_tx = False
    async with websockets.connect(ws_url) as ws:
        log.info(f"Connected to {ws_url} — 4ms Goertzel CW decoder active ({default_hz:.0f} Hz)")
        async def bus_loop():
            nonlocal is_tx
            async for raw in ws:
                if not isinstance(raw, str):
                    continue
                ev = json.loads(raw)
                if ev.get('event') == 'modem.tx_state':
                    is_tx = bool((ev.get('data') or {}).get('tx', False))
                    decoder.symbols = ''; decoder.tone_on = False; decoder.env_hist.clear()
                if ev.get("event") == "modem.rx_offset":
                    decoder.target_hz = float(ev.get("data", {}).get("hz", decoder.target_hz))
                    log.info(f"Updated CW RX offset -> {decoder.target_hz:.0f} Hz")
        async def aud_loop():
            if os.name == "nt":
                import sounddevice as sd
                sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "core"))
                from audio_engine import find_sd_device
                dev_idx = find_sd_device("USB AUDIO  CODEC", is_input=True)
                with sd.InputStream(device=dev_idx, samplerate=SAMPLE_RATE, channels=1, dtype="float32", blocksize=320) as st:
                    while True:
                        data, _ = await asyncio.to_thread(st.read, 320)
                        if is_tx: continue
                        text = decoder.process_block(data[:, 0])
                        if text:
                            await ws.send(json.dumps({"cmd": "PUBLISH", "event": "modem.decode", "data": {"protocol": "CW", "text": text}}))
                return
            proc = await asyncio.create_subprocess_exec(
                "parec", "--format=s16le", f"--rate={SAMPLE_RATE}", "--channels=1", "--latency-msec=40",
                stdout=asyncio.subprocess.PIPE, stderr=subprocess.DEVNULL)
            try:
                while True:
                    buf = await proc.stdout.readexactly(640)  # 320 samples = 40 ms
                    if is_tx: continue
                    samples = np.frombuffer(buf, dtype=np.int16).astype(np.float32) / 32768.0
                    text = decoder.process_block(samples)
                    if text:
                        await ws.send(json.dumps({
                            "cmd": "PUBLISH",
                            "event": "modem.decode",
                            "data": {"protocol": "CW", "offset_hz": round(decoder.target_hz), "text": text},
                        }))
            finally:
                proc.kill()
                await proc.wait()
        await asyncio.gather(bus_loop(), aud_loop())

async def run_forever(ws_url: str, default_hz: float) -> None:
    while True:
        try:
            await run_plugin(ws_url, default_hz)
        except Exception as e:
            log.warning(f"Retrying in 1.5s ({e})...")
            await asyncio.sleep(1.5)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ws", default="ws://127.0.0.1:8765")
    ap.add_argument("--hz", type=float, default=700.0)
    try:
        asyncio.run(run_forever(ap.parse_args().ws, ap.parse_args().hz))
    except KeyboardInterrupt:
        pass
