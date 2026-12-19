#!/usr/bin/env python3
"""WaveDeck OS — Deterministic Synthetic Loopback Test for CW, BPSK31 & RTTY"""
import argparse, sys, numpy as np
sys.path.insert(0, "plugins")
from cw_decoder import GoertzelCWDecoder, MORSE_TABLE
from psk_rtty_decoder import BPSK31Demod, RTTYDemod, VARICODE, BAUDOT_LTRS, BAUDOT_FIGS

FS = 8000
INV_MORSE = {v: k for k, v in MORSE_TABLE.items()}
INV_VARI = {v: k for k, v in VARICODE.items()}

def gen_cw(text="CQ DE AB2ED K", hz=700.0, wpm=20):
    dit = int(FS * (1.2 / wpm))
    env = [np.zeros(FS // 4)]
    for ch in text.upper():
        if ch == " ": env.append(np.zeros(dit * 4)); continue
        for sym in INV_MORSE.get(ch, ""):
            env.append(np.ones(dit if sym == "." else dit * 3))
            env.append(np.zeros(dit))
        env.append(np.zeros(dit * 2))
    env.append(np.zeros(FS // 2))
    e = np.concatenate(env)
    return (0.5 * e * np.sin(2 * np.pi * hz * np.arange(len(e)) / FS)).astype(np.float32)

def gen_psk31(text="CQ CQ DE AB2ED AB2ED K", hz=1500.0):
    sps = int(FS / 31.25)  # 256 samples/symbol
    bits = "0" * 32 + "".join(INV_VARI[c] + "00" for c in text if c in INV_VARI) + "1" * 16
    phase, segs = 1.0, []
    for b in bits:
        if b == "0":
            segs.append(phase * np.cos(np.pi * np.arange(sps) / sps))
            phase = -phase
        else:
            segs.append(np.full(sps, phase))
    bb = np.concatenate(segs)
    return (0.5 * bb * np.cos(2 * np.pi * hz * np.arange(len(bb)) / FS)).astype(np.float32)

def gen_rtty(text="CQ DE AB2ED K", hz=1500.0):
    spb = int(round(FS / 45.45))  # 176 samples/bit
    freqs = [hz + 85.0] * (FS // 4)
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
    ph = np.cumsum(2 * np.pi * np.array(freqs) / FS)
    return (0.5 * np.sin(ph)).astype(np.float32)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="WaveDeck OS Synthetic Decoder Test Harness")
    ap.add_argument("--noise", type=float, default=0.02, help="AWGN noise amplitude (default 0.02)")
    ap.add_argument("--offset", type=float, default=6.0, help="Carrier frequency offset in Hz to test AFC")
    args = ap.parse_args()
    rng = np.random.default_rng(42)
    add_n = lambda sig: (sig + args.noise * rng.standard_normal(len(sig))).astype(np.float32)

    print("CW   :", repr(GoertzelCWDecoder(700.0).process_block(add_n(gen_cw(hz=700.0 + args.offset)))))
    print("PSK31:", repr(BPSK31Demod(FS, 1500.0).process(add_n(gen_psk31(hz=1500.0 + args.offset)))))
    print("RTTY :", repr(RTTYDemod(FS, 1500.0).process(add_n(gen_rtty(hz=1500.0 + args.offset)))))
