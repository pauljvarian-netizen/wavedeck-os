#!/usr/bin/env python3
"""WaveDeck OS — Core Headless Radio Daemon (wavedeckd)"""

import argparse
import asyncio
import json
import logging
import math
import re
import time
from pathlib import Path
from typing import Any, Dict, Optional, Set

import serial
import websockets
import yaml

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("wavedeckd")


class RigDriver:
    """Translates normalized WaveDeck intents using a YAML rig profile."""

    def __init__(self, profile_path: Path, port_override: Optional[str] = None, sim: bool = False, trace_file: Optional[Path] = None):
        with open(profile_path, "r", encoding="utf-8") as f:
            self.profile: Dict[str, Any] = yaml.safe_load(f)

        self.meta = self.profile["meta"]
        self.transport = self.profile["transport"]
        self.capabilities = self.profile["capabilities"]
        self.modes_to_code: Dict[str, str] = self.profile["modes"]
        self.code_to_modes: Dict[str, str] = {v: k for k, v in self.modes_to_code.items()}
        self.read_cmds = self.profile["commands"]["read"]
        self.write_cmds = self.profile["commands"]["write"]

        self.sim = sim
        self.port_name = port_override or self.transport.get("default_port", "/dev/ttyUSB0")
        self.terminator = self.transport.get("terminator", ";").encode("ascii")
        self.ser: Optional[serial.Serial] = None
        self.trace_file = trace_file

        self.state: Dict[str, Any] = {
            "rig_id": self.meta["id"],
            "model": f"{self.meta['manufacturer']} {self.meta['model']}",
            "if_output": bool(self.capabilities.get("if_output", False)),
            "sim": self.sim,
            "connected": False,
            "freq_hz": 14074000,
            "mode": "DATA-U",
            "s_meter_raw": 0,
            "s_meter_dbm": -127,
            "tx": False,
            "timestamp": time.time(),
        }

    def _trace(self, direction: str, payload: str) -> None:
        if not self.trace_file:
            return
        with open(self.trace_file, "a", encoding="utf-8") as f:
            f.write(f"{time.time():.3f} {direction} {payload}\n")

    def connect(self) -> None:
        if self.sim:
            self.state["connected"] = True
            log.info(f"Started in SIMULATION mode for {self.state['model']} (if_output={self.state['if_output']})")
            return

        baud = int(self.transport.get("baud_rate", 38400))
        timeout = float(self.transport.get("timeout_ms", 250)) / 1000.0
        self.ser = serial.Serial(
            port=self.port_name,
            baudrate=baud,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=timeout,
        )
        self.ser.reset_input_buffer()
        self.state["connected"] = True
        log.info(f"Connected to {self.state['model']} on {self.port_name} @ {baud} baud")

    def close(self) -> None:
        if self.state.get("tx"):
            self.set_ptt(False)
        if self.ser and self.ser.is_open:
            self.ser.close()
        self.state["connected"] = False

    def _transact(self, cmd: str) -> Optional[str]:
        if self.sim or not self.ser or not self.ser.is_open:
            return None
        try:
            self._trace("TX>", cmd)
            self.ser.write(cmd.encode("ascii"))
            raw = self.ser.read_until(self.terminator)
            resp = raw.decode("ascii", errors="ignore").strip()
            self._trace("RX<", resp)
            return resp
        except serial.SerialException as e:
            log.error(f"Serial I/O error: {e}")
            self.state["connected"] = False
            return None

    def poll(self) -> Dict[str, Any]:
        if self.sim:
            noise = int(45 + 25 * math.sin(time.time() * 1.7))
            self.state["s_meter_raw"] = noise
            self.state["s_meter_dbm"] = round(-127 + (noise / 255.0) * 114, 1)
            self.state["timestamp"] = time.time()
            return self.state

        if "freq_vfo_a" in self.read_cmds:
            spec = self.read_cmds["freq_vfo_a"]
            resp = self._transact(spec["send"])
            if resp:
                m = re.match(spec["match"], resp)
                if m:
                    self.state["freq_hz"] = int(m.group(1))

        if "mode_main" in self.read_cmds:
            spec = self.read_cmds["mode_main"]
            resp = self._transact(spec["send"])
            if resp:
                m = re.match(spec["match"], resp)
                if m:
                    code = m.group(1)
                    self.state["mode"] = self.code_to_modes.get(code, f"RAW:{code}")

        if "s_meter" in self.read_cmds:
            spec = self.read_cmds["s_meter"]
            resp = self._transact(spec["send"])
            if resp:
                m = re.match(spec["match"], resp)
                if m:
                    raw_val = int(m.group(1))
                    self.state["s_meter_raw"] = raw_val
                    self.state["s_meter_dbm"] = round(-127 + (raw_val / 255.0) * 114, 1)

        if "tx_status" in self.read_cmds:
            spec = self.read_cmds["tx_status"]
            resp = self._transact(spec["send"])
            if resp:
                m = re.match(spec["match"], resp)
                if m:
                    self.state["tx"] = m.group(1) != "0"

        self.state["timestamp"] = time.time()
        return self.state
