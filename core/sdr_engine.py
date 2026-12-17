#!/usr/bin/env python3
"""WaveDeck OS — Continuous Threaded SDR Spectrum Engine (SoapySDR / RSP1B)"""

import logging
import math
import struct
import threading
import time
from typing import Optional

import numpy as np

try:
    import SoapySDR
    from SoapySDR import SOAPY_SDR_CF32, SOAPY_SDR_RX
    HAS_SOAPY = True
except ImportError:
    HAS_SOAPY = False

log = logging.getLogger("sdr_engine")

class SDREngine:
    """Continuously drains IQ samples in a background thread and computes averaged FFT frames."""

    def __init__(self, driver_name: str = "sdrplay", sample_rate: int = 2_000_000, fft_size: int = 1024, sim: bool = False):
        self.driver_name = driver_name
        self.sample_rate = sample_rate
        self.fft_size = fft_size
        self.sim = sim or not HAS_SOAPY
        self.center_freq_hz: int = 14_074_000
        self.gain_db: float = 38.0
        self.tx_muted: bool = False

        self.sdr = None
        self.rx_stream = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        self.window = np.hanning(self.fft_size).astype(np.float32)
        self.latest_bins = np.full(self.fft_size, -115.0, dtype=np.float32)
        self.frame_seq = 0

    def start(self) -> None:
        if self.sim:
            log.info(f"SDR Engine started in SIMULATION mode ({self.sample_rate/1e6:.1f} MSPS)")
            return
        try:
            self.sdr = SoapySDR.Device({"driver": self.driver_name})
            self.sdr.setSampleRate(SOAPY_SDR_RX, 0, float(self.sample_rate))
            self.sdr.setFrequency(SOAPY_SDR_RX, 0, float(self.center_freq_hz))
            self.sdr.setGain(SOAPY_SDR_RX, 0, float(self.gain_db))
            self.rx_stream = self.sdr.setupStream(SOAPY_SDR_RX, SOAPY_SDR_CF32)
            self.sdr.activateStream(self.rx_stream)
            self._running = True
            self._thread = threading.Thread(target=self._rx_worker, daemon=True)
            self._thread.start()
            log.info(f"Connected to SDR ({self.driver_name}) @ {self.sample_rate/1e6:.2f} MSPS (threaded)")
        except Exception as e:
            log.error(f"Failed to open SDR ({self.driver_name}): {e} — switching to SIM spectrum.")
            self.sim = True

    def _rx_worker(self) -> None:
        """Continuously reads IQ blocks and maintains an exponentially smoothed PSD."""
        read_len = self.fft_size * 4
        buf = np.zeros(read_len, dtype=np.complex64)
        ema_psd: Optional[np.ndarray] = None
        alpha = 0.35  # Smooths noise floor while keeping fast transients crisp

        while self._running and self.sdr and self.rx_stream is not None:
            sr = self.sdr.readStream(self.rx_stream, [buf], read_len, timeoutUs=100000)
            if sr.ret >= self.fft_size:
                # Average 4 non-overlapping FFT frames from this USB transfer
                n_frames = sr.ret // self.fft_size
                frames = buf[: n_frames * self.fft_size].reshape((n_frames, self.fft_size))
                fft_vals = np.fft.fftshift(np.fft.fft(frames * self.window, axis=1), axes=1)
                psd = np.mean(np.abs(fft_vals) / self.fft_size, axis=0)
                ema_psd = psd if ema_psd is None else (alpha * psd + (1.0 - alpha) * ema_psd)
                db_bins = (20.0 * np.log10(np.maximum(ema_psd, 1e-7))).astype(np.float32)
                with self._lock:
                    self.latest_bins = db_bins
                    self.frame_seq += 1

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

    def set_center_freq(self, freq_hz: int) -> None:
        if freq_hz == self.center_freq_hz:
            return
        self.center_freq_hz = int(freq_hz)
        if not self.sim and self.sdr:
            try:
                self.sdr.setFrequency(SOAPY_SDR_RX, 0, float(self.center_freq_hz))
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
