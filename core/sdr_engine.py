#!/usr/bin/env python3
"""WaveDeck OS — SDR Spectrum Engine (SoapySDR / RSP1B + Realistic Simulator)"""

import logging
import math
import struct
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
    """Captures IQ samples from an SDR (e.g., RSP1B) or simulates RF spectrum frames."""

    def __init__(self, driver_name: str = "sdrplay", sample_rate: int = 2_000_000, fft_size: int = 1024, sim: bool = False):
        self.driver_name = driver_name
        self.sample_rate = sample_rate
        self.fft_size = fft_size
        self.sim = sim or not HAS_SOAPY
        self.center_freq_hz: int = 14_074_000
        self.gain_db: float = 35.0
        self.tx_muted: bool = False
        self.sdr = None
        self.rx_stream = None
        self.window = np.hanning(self.fft_size).astype(np.float32)
        self.iq_buf = np.zeros(self.fft_size, dtype=np.complex64)

        if not sim and not HAS_SOAPY:
            log.warning("SoapySDR not found in this environment — falling back to simulated spectrum.")

    def start(self) -> None:
        if self.sim:
            log.info(f"SDR Engine started in SIMULATION mode ({self.sample_rate/1e6:.1f} MSPS, {self.fft_size}-bin FFT)")
            return
        try:
            self.sdr = SoapySDR.Device({"driver": self.driver_name})
            self.sdr.setSampleRate(SOAPY_SDR_RX, 0, float(self.sample_rate))
            self.sdr.setFrequency(SOAPY_SDR_RX, 0, float(self.center_freq_hz))
            self.sdr.setGain(SOAPY_SDR_RX, 0, float(self.gain_db))
            self.rx_stream = self.sdr.setupStream(SOAPY_SDR_RX, SOAPY_SDR_CF32)
            self.sdr.activateStream(self.rx_stream)
            log.info(f"Connected to SDR ({self.driver_name}) @ {self.sample_rate/1e6:.2f} MSPS")
        except Exception as e:
            log.error(f"Failed to open SDR ({self.driver_name}): {e} — switching to SIM spectrum.")
            self.sim = True

    def stop(self) -> None:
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
        bins = np.random.normal(-112.0, 2.4, self.fft_size).astype(np.float32)
        freqs = np.linspace(
            self.center_freq_hz - self.sample_rate / 2,
            self.center_freq_hz + self.sample_rate / 2,
            self.fft_size,
        )
        # Simulated signals on 20m (FT8 cluster around 14.074 MHz + CW/SSB beacons)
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
        """Returns packed binary frame: <dI + float32[fft_size] dBFS values."""
        if self.tx_muted:
            bins = np.full(self.fft_size, -135.0, dtype=np.float32)
        elif self.sim or not self.sdr:
            bins = self._generate_sim_bins()
        else:
            sr = self.sdr.readStream(self.rx_stream, [self.iq_buf], self.fft_size, timeoutUs=50000)
            if sr.ret > 0:
                windowed = self.iq_buf * self.window
                fft_vals = np.fft.fftshift(np.fft.fft(windowed))
                mag = np.abs(fft_vals) / self.fft_size
                bins = (20.0 * np.log10(np.maximum(mag, 1e-7))).astype(np.float32)
            else:
                bins = np.full(self.fft_size, -120.0, dtype=np.float32)

        header = struct.pack("<dI", float(self.center_freq_hz), int(self.sample_rate))
        return header + bins.tobytes()
