#!/usr/bin/env python3
import os, sys
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")
"""WaveDeck OS Plugin — Timing-Locked BPSK31 & ATC RTTY Decoder"""
import argparse, asyncio, json, logging, subprocess
import numpy as np
import websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s [psk_rtty] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("psk_rtty")
SAMPLE_RATE = 8000

VARICODE = {
    "1":" ","11":"e","101":"t","111":"o","1011":"a","1101":"i","1111":"n","10101":"r",
    "10111":"s","11011":"l","11101":"\n","11111":"\r","101011":"h","101101":"d","101111":"c",
    "110101":"w","110111":"u","111011":"m","111101":"f","111111":"p","1010111":".","1011011":"g",
    "1011101":"y","1011111":"b","1101011":"v","1101101":"k","1110101":",","1111011":"(","11110111":")",
    "1111101":"A","11101011":"B","10101101":"C","10110101":"D","1110111":"E","11011011":"F",
    "11111101":"G","101010101":"H","1111111":"I","111111101":"J","101111101":"K","11010111":"L",
    "10111011":"M","11011101":"N","10101011":"O","11010101":"P","111011101":"Q","10101111":"R",
    "1101111":"S","1101101":"T","101010111":"U","110110101":"V","101011101":"W","101110101":"X",
    "101111011":"Y","1010101101":"Z","10110111":"0","10111101":"1","11101101":"2","11111111":"3",
    "101110111":"4","101011011":"5","110101011":"6","110101101":"7","110101011":"8","110110111":"9",
    "110101":"-","110101111":"/","1010101111":"?","111111111":"!","111011111":"+","1010101":"=",
}
BAUDOT_LTRS = ["","E","\n","A"," ","S","I","U","\r","D","R","J","N","F","C","K","T","Z","L","W","H","Y","P","Q","O","B","G","","M","X","V",""]
BAUDOT_FIGS = ["","3","\n","-"," ","'","8","7","\r","$","4","\a",",","!",":","(","5","+",")","2","#","6","0","1","9","?","&","",".","/","=",""]

class BPSK31Demod:
    """31.25 baud BPSK31 with Squaring AFC and Early-Late symbol clock recovery."""
    def __init__(self, fs=SAMPLE_RATE, hz=1500.0):
        self.fs, self.base_hz, self.hz, self.phase = fs, float(hz), float(hz), 0.0
        self.decim, self.sps = 8, 32
        self.taps = np.hanning(65); self.taps /= np.sum(self.taps)
        self.st = np.zeros(64, dtype=np.complex64)
        self.rem = np.array([], dtype=np.complex64)
        self.ring = np.zeros(64, dtype=np.complex64)
        self.mu, self.prev_sym, self.bits, self.afc_buf = 32.0, complex(1.0, 0.0), "", []

    def set_carrier(self, hz):
        self.base_hz = self.hz = max(100.0, min(3500.0, float(hz)))

    def _afc_step(self, bb):
        self.afc_buf.extend(bb.tolist())
        if len(self.afc_buf) < 160: return
        seg = np.array(self.afc_buf[:160], dtype=np.complex64)
        self.afc_buf = self.afc_buf[160:]
        sq = seg * seg
        t = np.arange(len(sq), dtype=np.float64) / 1000.0
        best_df, best_p = 0.0, -1.0
        for df in np.linspace(-25.0, 25.0, 101):
            p = float(np.abs(np.dot(sq, np.exp(-2j * np.pi * (2.0 * df) * t))))
            if p > best_p: best_p, best_df = p, float(df)
        self.hz = max(self.base_hz - 30.0, min(self.base_hz + 30.0, self.hz + 0.5 * best_df))

    def process(self, x):
        out = []
        # Process in 800-sample (100ms) frames just like live parec audio
        for start in range(0, len(x), 800):
            blk = x[start:start + 800]
            n = len(blk)
            t = (np.arange(n, dtype=np.float64) + self.phase) / self.fs
            self.phase = (self.phase + n) % self.fs
            pad = np.concatenate([self.st, blk * np.exp(-2j * np.pi * self.hz * t).astype(np.complex64)])
            self.st = pad[-64:]
            comb = np.concatenate([self.rem, np.convolve(pad, self.taps, mode="valid")])
            nd = len(comb) // self.decim; self.rem = comb[nd * self.decim:]
            bb = comb[:nd * self.decim:self.decim]
            if len(bb) == 0: continue
            self._afc_step(bb)
            for z in bb:
                self.ring[:-1] = self.ring[1:]; self.ring[-1] = z
                self.mu -= 1.0
                if self.mu <= 0.0:
                    sym = self.ring[-9]
                    early = abs(self.ring[-17])
                    late = abs(self.ring[-1])
                    # Early-Late gate: if early > late, we sampled too late -> shorten next period
                    err = (late - early) / (early + late + 1e-6)
                    self.mu += self.sps + max(-2.5, min(2.5, 4.0 * err))
                    if abs(sym) < 1e-4:
                        self.prev_sym = sym; continue
                    self.bits += "1" if (sym * np.conj(self.prev_sym)).real > 0 else "0"
                    self.prev_sym = sym
                    if self.bits.endswith("00"):
                        ch = VARICODE.get(self.bits[:-2], "")
                        self.bits = ""
                        if ch: out.append(chr(10) if ch == chr(13) else ch)
                    elif len(self.bits) > 14:
                        self.bits = self.bits[-10:]
        return "".join(out)

class RTTYDemod:
    """45.45 baud, 170 Hz shift FSK demodulator with Automatic Threshold Control (ATC)."""
    def __init__(self, fs=SAMPLE_RATE, hz=1500.0, shift=170.0):
        self.fs, self.shift, self.phase, self.decim, self.spb = fs, shift, 0.0, 8, 22
        self.set_carrier(hz)
        self.taps = np.hanning(45); self.taps /= np.sum(self.taps)
        self.ms = np.zeros(44, dtype=np.complex64); self.ss = np.zeros(44, dtype=np.complex64)
        self.rem = np.array([], dtype=np.float32); self.m_pk = 0.01; self.s_pk = 0.01
        self.figs = False; self.state = "IDLE"; self.tick = 0; self.bits = []

    def set_carrier(self, hz):
        c = max(200.0, min(3400.0, float(hz)))
        self.m_hz, self.s_hz = c + self.shift / 2.0, c - self.shift / 2.0

    def process(self, x):
        n = len(x)
        if n == 0: return ""
        t = (np.arange(n, dtype=np.float64) + self.phase) / self.fs
        self.phase = (self.phase + n) % self.fs
        pm = np.concatenate([self.ms, x * np.exp(-2j * np.pi * self.m_hz * t).astype(np.complex64)]); self.ms = pm[-44:]
        ps = np.concatenate([self.ss, x * np.exp(-2j * np.pi * self.s_hz * t).astype(np.complex64)]); self.ss = ps[-44:]
        em = np.abs(np.convolve(pm, self.taps, mode="valid"))
        es = np.abs(np.convolve(ps, self.taps, mode="valid"))
        # Automatic Threshold Control normalizes Mark vs Space selective fading
        self.m_pk = max(float(np.max(em)), self.m_pk * 0.992)
        self.s_pk = max(float(np.max(es)), self.s_pk * 0.992)
        diff = ((em / (self.m_pk + 1e-6)) - (es / (self.s_pk + 1e-6))).astype(np.float32)
        comb = np.concatenate([self.rem, diff]); nd = len(comb) // self.decim; self.rem = comb[nd * self.decim:]
        out = []
        for v in comb[:nd * self.decim:self.decim]:
            mk = v > 0.0
            if self.state == "IDLE" and not mk: self.state, self.tick = "START", 0
            elif self.state == "START":
                self.tick += 1
                if self.tick == 11: self.state, self.tick, self.bits = ("BITS", 0, []) if not mk else ("IDLE", 0, [])
            elif self.state == "BITS":
                self.tick += 1
                if self.tick == self.spb:
                    self.tick = 0; self.bits.append(1 if mk else 0)
                    if len(self.bits) == 5: self.state = "STOP"
            elif self.state == "STOP":
                self.tick += 1
                if self.tick == self.spb:
                    if mk:
                        code = sum(b << i for i, b in enumerate(self.bits))
                        if code == 27: self.figs = True
                        elif code == 31: self.figs = False
                        else:
                            ch = (BAUDOT_FIGS if self.figs else BAUDOT_LTRS)[code]
                            if ch and ch != "\r": out.append(ch)
                    self.state = "IDLE"
        return "".join(out)

async def run_plugin(ws_url):
    mode, hz = "OFF", 1500.0
    psk, rtty = BPSK31Demod(SAMPLE_RATE, hz), RTTYDemod(SAMPLE_RATE, hz)
    async with websockets.connect(ws_url) as ws:
        log.info(f"Connected to {ws_url} — AFC PSK31 & ATC RTTY ready ({hz:.0f} Hz)")
        async def bus_loop():
            nonlocal mode, hz
            async for raw in ws:
                if not isinstance(raw, str): continue
                ev = json.loads(raw); en = ev.get("event", ""); ed = ev.get("data") or {}
                if en == "modem.rx_offset":
                    hz = float(ed.get("hz", hz)); psk.set_carrier(hz); rtty.set_carrier(hz)
                    log.info(f"Retuned PSK31/RTTY RX offset -> {hz:.0f} Hz")
                elif en == "modem.psk_rtty_mode":
                    mode = str(ed.get("mode", "OFF")).upper()
                    log.info(f"PSK31/RTTY mode -> {mode}")
        async def aud_loop():
            if os.name == "nt":
                import sounddevice as sd
                sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "core"))
                from audio_engine import find_sd_device
                dev_idx = find_sd_device("USB AUDIO  CODEC", is_input=True)
                with sd.InputStream(device=dev_idx, samplerate=SAMPLE_RATE, channels=1, dtype="float32", blocksize=800) as st:
                    while True:
                        data, _ = await asyncio.to_thread(st.read, 800)
                        if mode == "OFF": continue
                        txt = psk.process(data[:, 0]) if mode == "PSK31" else rtty.process(data[:, 0])
                        if txt:
                            await ws.send(json.dumps({"cmd": "PUBLISH", "event": "modem.decode", "data": {"protocol": mode, "text": txt}}))
                return
            proc = await asyncio.create_subprocess_exec(
                "parec", "--format=s16le", f"--rate={SAMPLE_RATE}", "--channels=1", "--latency-msec=80",
                stdout=asyncio.subprocess.PIPE, stderr=subprocess.DEVNULL)
            try:
                while True:
                    buf = await proc.stdout.readexactly(1600)
                    if mode == "OFF": continue
                    x = np.frombuffer(buf, dtype=np.int16).astype(np.float32) / 32768.0
                    txt = psk.process(x) if mode == "PSK31" else rtty.process(x)
                    if txt:
                        await ws.send(json.dumps({"cmd": "PUBLISH", "event": "modem.decode", "data": {"protocol": mode, "text": txt}}))
            finally:
                proc.kill(); await proc.wait()
        await asyncio.gather(bus_loop(), aud_loop())

async def run_forever(ws_url):
    while True:
        try: await run_plugin(ws_url)
        except Exception as e: log.warning(f"Retrying in 1.5s ({e})..."); await asyncio.sleep(1.5)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ws", default="ws://127.0.0.1:8765")
    try: asyncio.run(run_forever(ap.parse_args().ws))
    except KeyboardInterrupt: pass
