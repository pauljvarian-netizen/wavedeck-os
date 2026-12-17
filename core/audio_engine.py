#!/usr/bin/env python3
"""WaveDeck OS — Narrowband USB Audio Engine (0–3500 Hz FFT + RMS Level)"""

import logging
import math
import re
import struct
import subprocess
import threading
import time
from typing import Optional

import numpy as np

log = logging.getLogger("audio_engine")

AUDIO_MAGIC = 0x41554430  # "AUD0" header so UI distinguishes audio FFT from wideband RF FFT

class AudioEngine:
    """Captures 48 kHz mono audio from the transceiver's USB CODEC and computes 0–3500 Hz FFT."""

    def __init__(self, device_match: str = "USB AUDIO  CODEC", sample_rate: int = 48000, sim: bool = False):
        self.device_match = device_match
        self.sample_rate = sample_rate
        self.sim = sim
        self.fft_size = 2048  # ~23.4 Hz/bin -> 150 bins cover 0–3515 Hz
        self.out_bins = 150
        self.max_hz = (self.out_bins * self.sample_rate) / self.fft_size

        self.alsa_dev: Optional[str] = None
        self.rx_db: float = -60.0
        self.active: bool = False
        self._running = False
        self._proc: Optional[subprocess.Popen] = None
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        self.window = np.hanning(self.fft_size).astype(np.float32)
        self.latest_bins = np.full(self.out_bins, -90.0, dtype=np.float32)

    def _find_alsa_device(self) -> Optional[str]:
        try:
            out = subprocess.check_output(["arecord", "-l"], text=True, stderr=subprocess.DEVNULL)
            target = " ".join(self.device_match.lower().split())
            for line in out.splitlines():
                if line.startswith("card ") and target in " ".join(line.lower().split()):
                    m = re.match(r"^card (\d+):.*device (\d+):", line)
                    if m:
                        return f"plughw:{m.group(1)},{m.group(2)}"
        except Exception:
            pass
        return None

    def start(self) -> None:
        if self.sim:
            self.active = True
            log.info("Audio Engine started in SIMULATION mode (0–3515 Hz)")
            return

        self.alsa_dev = self._find_alsa_device()
        if not self.alsa_dev:
            log.warning(f"Audio device matching '{self.device_match}' not found — running simulated audio FFT.")
            self.sim = True
            self.active = True
            return

        try:
            use_dev = "default" if subprocess.call(["arecord", "-D", "default", "-d", "1", "/dev/null"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) == 0 else self.alsa_dev
            cmd = ["arecord", "-D", use_dev, "-f", "S16_LE", "-r", str(self.sample_rate), "-c", "1", "-t", "raw", "-q"]
            self._proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            self._running = True
            self.active = True
            self._thread = threading.Thread(target=self._audio_worker, daemon=True)
            self._thread.start()
            log.info(f"Audio Engine capturing {self.device_match} on {self.alsa_dev} @ {self.sample_rate} Hz")
        except Exception as e:
            log.error(f"Audio capture failed ({e}) — switching to SIM audio.")
            self.sim = True
            self.active = True

    def _audio_worker(self) -> None:
        chunk_bytes = self.fft_size * 2  # 16-bit mono
        ema_psd: Optional[np.ndarray] = None
        while self._running and self._proc and self._proc.stdout:
            raw = self._proc.stdout.read(chunk_bytes)
            if len(raw) < chunk_bytes:
                break
            samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            rms = float(np.sqrt(np.mean(samples ** 2)))
            db = round(20.0 * math.log10(max(rms, 1e-6)), 1)

            spec = np.abs(np.fft.rfft(samples * self.window))[: self.out_bins] / (self.fft_size / 2.0)
            ema_psd = spec if ema_psd is None else (0.45 * spec + 0.55 * ema_psd)
            db_bins = (20.0 * np.log10(np.maximum(ema_psd, 1e-6))).astype(np.float32)

            with self._lock:
                self.rx_db = db
                self.latest_bins = db_bins

    def stop(self) -> None:
        self._running = False
        if self._proc:
            try:
                self._proc.terminate()
            except Exception:
                pass
        if self._thread:
            self._thread.join(timeout=0.5)
        self.active = False

    def _sim_bins(self) -> np.ndarray:
        t = time.time()
        bins = np.random.normal(-78.0, 2.2, self.out_bins).astype(np.float32)
        freqs = np.linspace(0, self.max_hz, self.out_bins)
        # Simulated FT8/JS8 tones at 1000 Hz, 1450 Hz, and 2120 Hz
        for tone_hz, amp in [(1000.0, 38.0), (1450.0, 32.0), (2120.0, 29.0)]:
            bins += (amp * np.exp(-0.5 * ((freqs - tone_hz) / 28.0) ** 2)).astype(np.float32)
        self.rx_db = round(-36.0 + 2.5 * math.sin(t * 2.0), 1)
        return bins

    def read_frame_bytes(self) -> bytes:
        """Returns packed binary frame: <If + float32[out_bins] dBFS values."""
        if self.sim:
            bins = self._sim_bins()
        else:
            with self._lock:
                bins = self.latest_bins.copy()
        header = struct.pack("<If", AUDIO_MAGIC, float(self.max_hz))
        return header + bins.tobytes()
