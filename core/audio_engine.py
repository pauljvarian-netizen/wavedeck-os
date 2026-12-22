#!/usr/bin/env python3
"""WaveDeck OS ? Cross-Platform Narrowband USB Audio FFT & PCM Engine."""

from collections import deque
import logging
import math
import os
import re
import struct
import subprocess
import threading
import time
from typing import Optional

import numpy as np

try:
    import sounddevice as sd
except Exception:
    sd = None

log = logging.getLogger("audio_engine")

AUDIO_MAGIC = 0x41554430  # "WDA1"
PCM_MAGIC = 0x50434D30    # "WDP1"
TX_AUDIO_MAGIC = 0x54584130  # "TXA0"


def find_sd_device(match: str, is_input: bool = True) -> Optional[int]:
    if sd is None:
        return None
    target = " ".join(match.lower().split())
    try:
        devices = sd.query_devices()
        hostapis = sd.query_hostapis()
        best_idx = None
        for idx, dev in enumerate(devices):
            ch_key = "max_input_channels" if is_input else "max_output_channels"
            if dev.get(ch_key, 0) < 1:
                continue
            name_norm = " ".join(str(dev.get("name", "")).lower().split())
            if target in name_norm:
                api_name = str(hostapis[dev["hostapi"]]["name"]).lower()
                if "mme" in api_name or "alsa" in api_name or "pulse" in api_name or "pipewire" in api_name:
                    return idx
                if best_idx is None:
                    best_idx = idx
        return best_idx
    except Exception:
        return None


class AudioEngine:
    """Captures 48 kHz mono audio from the transceiver's USB CODEC and computes 0-3500 Hz FFT."""

    def __init__(self, device_match: str = "USB AUDIO  CODEC", sample_rate: int = 48000, sim: bool = False):
        self.device_match = device_match
        self.sample_rate = sample_rate
        self.sim = sim
        self.fft_size = 2048  # ~23.4 Hz/bin -> 150 bins cover 0-3515 Hz
        self.out_bins = 150
        self.max_hz = (self.out_bins * self.sample_rate) / self.fft_size

        self.alsa_dev: Optional[str] = None
        self.sd_in_idx: Optional[int] = None
        self.sd_out_idx: Optional[int] = None
        self.rx_db: float = -60.0
        self.active: bool = False
        self._running = False
        self._proc: Optional[subprocess.Popen] = None
        self._sd_in = None
        self._sd_out = None
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        self.window = np.hanning(self.fft_size).astype(np.float32)
        self.latest_bins = np.full(self.out_bins, -90.0, dtype=np.float32)
        self.pcm_streaming: bool = False
        self._pcm_queue: deque[bytes] = deque(maxlen=25)
        self._tx_proc: Optional[subprocess.Popen] = None
        self._tx_lock = threading.Lock()
        self._sim_phase: float = 0.0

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

    def _process_samples(self, samples: np.ndarray, ema_psd: Optional[np.ndarray]) -> Optional[np.ndarray]:
        rms = float(np.sqrt(np.mean(samples ** 2)))
        db = round(20.0 * math.log10(max(rms, 1e-6)), 1)
        spec = np.abs(np.fft.rfft(samples * self.window))[: self.out_bins] / (self.fft_size / 2.0)
        ema_psd = spec if ema_psd is None else (0.45 * spec + 0.55 * ema_psd)
        db_bins = (20.0 * np.log10(np.maximum(ema_psd, 1e-6))).astype(np.float32)
        with self._lock:
            self.rx_db = db
            self.latest_bins = db_bins
            if self.pcm_streaming:
                raw_i16 = np.clip(samples * 32767.0, -32768, 32767).astype(np.int16)
                self._pcm_queue.append(raw_i16[::3].tobytes())
        return ema_psd

    def start(self) -> None:
        if self.sim:
            self.active = True
            log.info("Audio Engine started in SIMULATION mode (0-3515 Hz)")
            return

        self.sd_in_idx = find_sd_device(self.device_match, is_input=True)
        self.sd_out_idx = find_sd_device(self.device_match, is_input=False)
        if os.name == 'nt' and self.sd_in_idx is not None and sd is not None:
            try:
                dev_name = sd.query_devices(self.sd_in_idx)["name"]
                self._sd_in = sd.InputStream(
                    device=self.sd_in_idx,
                    samplerate=self.sample_rate,
                    channels=1,
                    dtype="float32",
                    blocksize=self.fft_size,
                )
                self._sd_in.start()
                self._running = True
                self.active = True
                self._thread = threading.Thread(target=self._sd_worker, daemon=True)
                self._thread.start()
                log.info(f"Audio Engine capturing '{dev_name}' (sounddevice #{self.sd_in_idx}) @ {self.sample_rate} Hz")
                return
            except Exception as e:
                log.warning(f"sounddevice capture failed ({e}), trying ALSA fallback...")

        self.alsa_dev = self._find_alsa_device()
        if not self.alsa_dev:
            log.warning(f"Audio device matching '{self.device_match}' not found -- running simulated audio FFT.")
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
            log.error(f"Audio capture failed ({e}) -- switching to SIM audio.")
            self.sim = True
            self.active = True


    def _sd_worker(self) -> None:
        ema_psd: Optional[np.ndarray] = None
        while self._running and self._sd_in is not None:
            try:
                data, _ = self._sd_in.read(self.fft_size)
                if len(data) < self.fft_size:
                    break
                ema_psd = self._process_samples(data[:, 0], ema_psd)
            except Exception:
                break

    def _audio_worker(self) -> None:
        chunk_bytes = self.fft_size * 2  # 16-bit mono
        ema_psd: Optional[np.ndarray] = None
        while self._running and self._proc and self._proc.stdout:
            raw = self._proc.stdout.read(chunk_bytes)
            if len(raw) < chunk_bytes:
                break
            samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
            ema_psd = self._process_samples(samples, ema_psd)

    def stop_tx_playback(self) -> None:
        with self._tx_lock:
            if self._sd_out is not None:
                try:
                    self._sd_out.stop()
                    self._sd_out.close()
                except Exception:
                    pass
                self._sd_out = None
            if self._tx_proc:
                try:
                    if self._tx_proc.stdin:
                        self._tx_proc.stdin.close()
                    self._tx_proc.terminate()
                except Exception:
                    pass
                self._tx_proc = None

    def write_tx_pcm(self, pcm_16k_bytes: bytes) -> None:
        if self.sim or not pcm_16k_bytes:
            return
        s16 = np.frombuffer(pcm_16k_bytes, dtype=np.int16)
        if s16.size == 0:
            return
        up48 = np.repeat(s16, 3)
        with self._tx_lock:
            if os.name == 'nt' and self.sd_out_idx is not None and sd is not None:
                try:
                    if self._sd_out is None:
                        self._sd_out = sd.OutputStream(
                            device=self.sd_out_idx,
                            samplerate=self.sample_rate,
                            channels=1,
                            dtype="int16",
                        )
                        self._sd_out.start()
                    self._sd_out.write(up48.reshape(-1, 1))
                    return
                except Exception as e:
                    log.error(f"TX sounddevice playback failed: {e}")
                    self._sd_out = None
            if self._tx_proc is None or self._tx_proc.poll() is not None:
                try:
                    self._tx_proc = subprocess.Popen(
                        ["paplay", "--raw", "--format=s16le", f"--rate={self.sample_rate}", "--channels=1"],
                        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    )
                except Exception as e:
                    log.error(f"TX audio playback failed: {e}")
                    self._tx_proc = None
                    return
            if self._tx_proc and self._tx_proc.stdin:
                try:
                    self._tx_proc.stdin.write(up48.tobytes())
                    self._tx_proc.stdin.flush()
                except Exception:
                    self._tx_proc = None

    def read_pcm_bytes(self) -> Optional[bytes]:
        if not self.pcm_streaming:
            return None
        if self.sim:
            n = 1066
            t = (np.arange(n, dtype=np.float32) / 16000.0) + self._sim_phase
            self._sim_phase = float((t[-1] + (1.0 / 16000.0)) % 1.0)
            tone = (np.sin(2.0 * np.pi * 700.0 * t) * 9000.0).astype(np.int16)
            return struct.pack("<II", PCM_MAGIC, 16000) + tone.tobytes()
        with self._lock:
            if not self._pcm_queue:
                return None
            chunks = list(self._pcm_queue)
            self._pcm_queue.clear()
        return struct.pack("<II", PCM_MAGIC, 16000) + b"".join(chunks)

    def stop(self) -> None:
        self._running = False
        self.stop_tx_playback()
        if self._sd_in is not None:
            try:
                self._sd_in.stop()
                self._sd_in.close()
            except Exception:
                pass
            self._sd_in = None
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
