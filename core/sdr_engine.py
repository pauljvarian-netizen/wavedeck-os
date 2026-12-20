#!/usr/bin/env python3
"""WaveDeck OS — Continuous Threaded SDR Spectrum Engine (SoapySDR / RSP1B)
Includes Low-IF offset tuning (eliminating zero-IF DC spikes) and per-band LNA/gain memory.
"""

import json
import logging
import math
from pathlib import Path
import struct
import threading
import time
from typing import Dict, Optional

import numpy as np

try:
    import SoapySDR
    from SoapySDR import SOAPY_SDR_CF32, SOAPY_SDR_RX
    HAS_SOAPY = True
except ImportError:
    HAS_SOAPY = False

log = logging.getLogger("sdr_engine")

BAND_RANGES = [
    ("160m", 1_800_000, 2_000_000),
    ("80m", 3_500_000, 4_000_000),
    ("60m", 5_330_000, 5_410_000),
    ("40m", 7_000_000, 7_300_000),
    ("30m", 10_100_000, 10_150_000),
    ("20m", 14_000_000, 14_350_000),
    ("17m", 18_068_000, 18_168_000),
    ("15m", 21_000_000, 21_450_000),
    ("12m", 24_890_000, 24_990_000),
    ("10m", 28_000_000, 29_700_000),
    ("6m", 50_000_000, 54_000_000),
]

DEFAULT_BAND_GAINS: Dict[str, float] = {
    "160m": 28.0, "80m": 30.0, "60m": 32.0, "40m": 34.0,
    "30m": 36.0, "20m": 38.0, "17m": 40.0, "15m": 42.0,
    "12m": 44.0, "10m": 45.0, "6m": 48.0, "GEN": 38.0,
}

def freq_to_band(freq_hz: int) -> str:
    for name, lo, hi in BAND_RANGES:
        if lo <= freq_hz <= hi:
            return name
    return "GEN"

class SDREngine:
    """Continuously drains IQ samples in a background thread and computes Low-IF shifted FFT frames."""

    def __init__(
        self,
        driver_name: str = "sdrplay",
        sample_rate: int = 2_000_000,
        fft_size: int = 1024,
        lo_offset_bins: int = 32,  # +32 bins @ 2 MSPS/1024 = +62.5 kHz Low-IF offset
        memory_path: Optional[Path] = None,
        sim: bool = False,
    ):
        self.driver_name = driver_name
        self.sample_rate = sample_rate
        self.fft_size = fft_size
        self.lo_offset_bins = int(lo_offset_bins)
        self.lo_offset_hz = int(round(self.lo_offset_bins * (self.sample_rate / self.fft_size)))
        self.sim = sim or not HAS_SOAPY

        self.center_freq_hz: int = 14_074_000
        self.current_band: str = freq_to_band(self.center_freq_hz)
        self.memory_path = memory_path or (Path(__file__).resolve().parent.parent / "rigs" / "sdr_band_memory.json")
        self.band_gains: Dict[str, float] = self._load_band_memory()
        self.gain_db: float = self.band_gains.get(self.current_band, 38.0)
        self.tx_muted: bool = False

        self.sdr = None
        self.rx_stream = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        self.window = np.hanning(self.fft_size).astype(np.float32)
        self.latest_bins = np.full(self.fft_size, -115.0, dtype=np.float32)

    def _load_band_memory(self) -> Dict[str, float]:
        gains = dict(DEFAULT_BAND_GAINS)
        try:
            if self.memory_path.exists():
                saved = json.loads(self.memory_path.read_text())
                if isinstance(saved, dict):
                    for k, v in saved.items():
                        gains[str(k)] = float(v)
        except Exception as e:
            log.debug(f"Could not read SDR band memory: {e}")
        return gains

    def _save_band_memory(self) -> None:
        try:
            self.memory_path.parent.mkdir(parents=True, exist_ok=True)
            self.memory_path.write_text(json.dumps(self.band_gains, indent=2, sort_keys=True))
        except Exception as e:
            log.debug(f"Could not save SDR band memory: {e}")

    def _hw_lo_hz(self) -> float:
        return float(self.center_freq_hz + self.lo_offset_hz)

    def start(self) -> None:
        if self.sim:
            log.info(f"SDR Engine started in SIM mode (Low-IF +{self.lo_offset_hz/1000:.1f} kHz, band={self.current_band}, gain={self.gain_db:.1f} dB)")
            return
        try:
            self.sdr = SoapySDR.Device({"driver": self.driver_name})
            self.sdr.setSampleRate(SOAPY_SDR_RX, 0, float(self.sample_rate))
            self.sdr.setFrequency(SOAPY_SDR_RX, 0, self._hw_lo_hz())
            self.sdr.setGainMode(SOAPY_SDR_RX, 0, False)
            self.sdr.setGain(SOAPY_SDR_RX, 0, float(self.gain_db))
            self.rx_stream = self.sdr.setupStream(SOAPY_SDR_RX, SOAPY_SDR_CF32)
            status = self.sdr.activateStream(self.rx_stream)
            if status != 0:
                raise RuntimeError(f"activateStream returned error code {status}")
            self._running = True
            self._thread = threading.Thread(target=self._rx_worker, daemon=True)
            self._thread.start()
            log.info(f"Connected to SDR ({self.driver_name}) @ {self.sample_rate/1e6:.2f} MSPS | Low-IF +{self.lo_offset_hz/1000:.1f} kHz | {self.current_band} gain={self.gain_db:.1f} dB")
        except Exception as e:
            log.error(f"SDR start failed ({e}) — try 'sudo systemctl restart sdrplay'. Falling back to SIM.")
            self.stop()
            self.sim = True

    def _rx_worker(self) -> None:
        read_len = self.fft_size * 4
        buf = np.zeros(read_len, dtype=np.complex64)
        ema_psd: Optional[np.ndarray] = None
        alpha = 0.35
        dc_idx = self.fft_size // 2

        while self._running and self.sdr and self.rx_stream is not None:
            sr = self.sdr.readStream(self.rx_stream, [buf], read_len, timeoutUs=100000)
            if sr.ret >= self.fft_size:
                n_frames = sr.ret // self.fft_size
                frames = buf[: n_frames * self.fft_size].reshape((n_frames, self.fft_size))
                fft_vals = np.fft.fftshift(np.fft.fft(frames * self.window, axis=1), axes=1)
                psd = np.mean(np.abs(fft_vals) / self.fft_size, axis=0)

                # Notch out the hardware DC bin (now parked +lo_offset_bins away from VFO)
                if 1 <= dc_idx < self.fft_size - 1:
                    psd[dc_idx] = 0.5 * (psd[dc_idx - 1] + psd[dc_idx + 1])

                # Shift spectrum back by +lo_offset_bins so VFO center is dead-center & DC-spike-free
                if self.lo_offset_bins != 0:
                    psd = np.roll(psd, self.lo_offset_bins)

                ema_psd = psd if ema_psd is None else (alpha * psd + (1.0 - alpha) * ema_psd)
                db_bins = (20.0 * np.log10(np.maximum(ema_psd, 1e-7))).astype(np.float32)
                with self._lock:
                    self.latest_bins = db_bins

    def stop(self) -> None:
        self._running = False
        if self._thread:
            self._thread.join(timeout=0.5)
        if self.sdr and self.rx_stream is not None:
            try:
                self.sdr.deactivateStream(self.rx_stream)
                self.sdr.closeStream(self.rx_stream)
            except Exception:
                pass
        self.rx_stream = None
        self.sdr = None

    def set_gain(self, gain_db: float, persist: bool = True) -> float:
        clamped = round(max(0.0, min(60.0, float(gain_db))), 1)
        self.gain_db = clamped
        self.band_gains[self.current_band] = clamped
        if persist:
            self._save_band_memory()
        if not self.sim and self.sdr:
            try:
                self.sdr.setGain(SOAPY_SDR_RX, 0, clamped)
            except Exception as e:
                log.debug(f"SDR gain error: {e}")
        return clamped

    def set_center_freq(self, freq_hz: int) -> None:
        freq_hz = int(freq_hz)
        new_band = freq_to_band(freq_hz)
        if new_band != self.current_band:
            self.current_band = new_band
            restored_gain = self.band_gains.get(new_band, 38.0)
            log.info(f"Band change -> {new_band}: restoring SDR gain {restored_gain:.1f} dB")
            self.set_gain(restored_gain, persist=False)

        if freq_hz == self.center_freq_hz:
            return
        self.center_freq_hz = freq_hz
        if not self.sim and self.sdr:
            try:
                self.sdr.setFrequency(SOAPY_SDR_RX, 0, self._hw_lo_hz())
            except Exception as e:
                log.debug(f"SDR tune error: {e}")

    def _generate_sim_bins(self) -> np.ndarray:
        t = time.time()
        bins = np.random.normal(-112.0, 2.0, self.fft_size).astype(np.float32)
        freqs = np.linspace(
            self.center_freq_hz - self.sample_rate / 2,
            self.center_freq_hz + self.sample_rate / 2,
            self.fft_size,
        )
        signals = [
            (14_074_500, 1800, 32.0 * (0.6 + 0.4 * math.sin(t * 2.1))),
            (14_075_400, 1200, 26.0 * (0.5 + 0.5 * math.cos(t * 1.7))),
            (14_060_000, 350, 28.0 * (1.0 if math.sin(t * 6.0) > 0 else 0.0)),
            (14_195_000, 2600, 24.0 * (0.7 + 0.3 * math.sin(t * 3.3))),
        ]
        for sig_f, bw, amp in signals:
            if abs(sig_f - self.center_freq_hz) < self.sample_rate / 2:
                bins += (amp * np.exp(-0.5 * ((freqs - sig_f) / bw) ** 2)).astype(np.float32)
        return bins

    def read_frame_bytes(self) -> bytes:
        if self.tx_muted:
            bins = np.full(self.fft_size, -135.0, dtype=np.float32)
        elif self.sim or not self.sdr:
            bins = self._generate_sim_bins()
        else:
            with self._lock:
                bins = self.latest_bins.copy()

        header = struct.pack("<dI", float(self.center_freq_hz), int(self.sample_rate))
        return header + bins.tobytes()
