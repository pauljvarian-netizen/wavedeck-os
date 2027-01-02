import os, sys
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")
#!/usr/bin/env python3
"""WaveDeck OS — Core Headless Radio & SDR Daemon (wavedeckd)"""

import argparse
import asyncio
import json
import sys
import logging
import math
import re
import subprocess
import functools
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Optional, Set

import serial
import websockets
import yaml

from audio_engine import AudioEngine, TX_AUDIO_MAGIC
from rigctl_bridge import RigctlBridge
from sdr_engine import SDREngine
from rig_loader import load_rig_profile
from setup_manager import get_setup_payload, load_station_config, save_station_config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("wavedeckd")

class RigDriver:
    """Translates normalized WaveDeck intents using a YAML rig profile."""

    def __init__(self, profile_path: Path, port_override: Optional[str] = None, sim: bool = False, trace_file: Optional[Path] = None):
        self.profile: Dict[str, Any] = load_rig_profile(profile_path)

        self.meta = self.profile["meta"]
        self.transport = self.profile["transport"]
        self.capabilities = self.profile["capabilities"]
        self.modes_to_code: Dict[str, str] = self.profile["modes"]
        self.code_to_modes: Dict[str, str] = {v: k for k, v in self.modes_to_code.items()}
        self.read_cmds = self.profile["commands"]["read"]
        self.write_cmds = self.profile["commands"]["write"]

        self.sim = sim
        self.port_name = port_override or self.transport.get("default_port", "/dev/ttyUSB0")
        self.framing = self.transport.get("framing", "ascii").lower()
        self.terminator = b"\xfd" if self.framing == "civ_hex" else self.transport.get("terminator", ";").encode("ascii")
        self.ser: Optional[serial.Serial] = None
        self._io_lock = threading.Lock()
        self._poll_tick = 0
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
            "freq_b_hz": 14195000,
            "rf_power": 35,
            "af_gain": 80,
            "rf_gain": 255,
            "nb": False,
            "nr": False,
            "if_shift": 0,
            "notch": 0,
            "alc_raw": 0,
            "po_raw": 0,
            "swr_raw": 0,
            "usb_audio": "UNKNOWN",
            "audio_rx_db": -60.0,
            "alc_raw": 0,
            "po_raw": 0,
            "swr_raw": 0,
            "usb_audio": "UNKNOWN",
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
        self.ser = serial.Serial()
        self.ser.port = self.port_name
        self.ser.baudrate = baud
        self.ser.bytesize = serial.EIGHTBITS
        self.ser.parity = serial.PARITY_NONE
        self.ser.stopbits = serial.STOPBITS_ONE
        self.ser.timeout = timeout
        self.ser.dtr = False
        self.ser.rts = False
        self.ser.open()
        self.ser.reset_input_buffer()
        audio_hint = self.profile.get("audio", {}).get("device_match", "")
        if audio_hint:
            if os.name == "nt":
                try:
                    from audio_engine import find_sd_device
                    self.state["usb_audio"] = "READY" if find_sd_device(audio_hint, is_input=True) is not None else "MISSING"
                except Exception:
                    self.state["usb_audio"] = "UNKNOWN"
            else:
                try:
                    out = subprocess.check_output(["arecord", "-l"], text=True, stderr=subprocess.DEVNULL)
                    self.state["usb_audio"] = "READY" if " ".join(audio_hint.lower().split()) in " ".join(out.lower().split()) else "MISSING"
                except Exception:
                    self.state["usb_audio"] = "UNKNOWN"
        self.state["connected"] = True
        log.info(f"Connected to {self.state['model']} on {self.port_name} @ {baud} baud")

    def close(self) -> None:
        if self.state.get("tx"):
            self.set_ptt(False)
        if self.ser and self.ser.is_open:
            self.ser.close()
        self.state["connected"] = False

    @staticmethod
    def _hz_to_civ_bcd(freq_hz: int) -> str:
        s = f"{int(freq_hz):010d}"
        pairs = [s[8:10], s[6:8], s[4:6], s[2:4], s[0:2]]
        return " ".join(pairs)

    @staticmethod
    def _civ_bcd_to_hz(bcd_str: str) -> int:
        pairs = bcd_str.strip().split()
        if len(pairs) != 5:
            return 0
        digits = "".join(reversed(pairs))
        return int(digits)

    @staticmethod
    def _val_to_civ_bcd(val: int) -> str:
        clamped = max(0, min(255, int(val)))
        s = f"{clamped:04d}"
        return f"{s[0:2]} {s[2:4]}"

    def _transact(self, cmd: str) -> Optional[str]:
        if self.sim or not self.ser or not self.ser.is_open:
            return None
        with self._io_lock:
            try:
                self._trace("TX>", cmd)
                if self.framing == "civ_hex":
                    tx_bytes = bytes.fromhex(cmd)
                    self.ser.reset_input_buffer()
                    self.ser.write(tx_bytes)
                    raw = self.ser.read_until(b"\xfd")
                    if raw == tx_bytes:
                        raw = self.ser.read_until(b"\xfd")
                    resp = " ".join(f"{b:02X}" for b in raw)
                else:
                    self.ser.reset_input_buffer()
                    self.ser.write(cmd.encode("ascii"))
                    raw = self.ser.read_until(self.terminator)
                    resp = raw.decode("ascii", errors="ignore").strip()
                self._trace("RX<", resp)
                return resp
            except (serial.SerialException, ValueError) as e:
                log.error(f"Serial I/O error: {e}")
                self.state["connected"] = False
                return None

    def _write_raw(self, cmd: str) -> bool:
        if self.sim or not self.ser or not self.ser.is_open:
            return False
        with self._io_lock:
            try:
                self._trace("TX>", cmd)
                if self.framing == "civ_hex":
                    tx_bytes = bytes.fromhex(cmd)
                    self.ser.write(tx_bytes)
                    self.ser.flush()
                    self.ser.read_until(b"\xfd")
                else:
                    self.ser.write(cmd.encode("ascii"))
                    self.ser.flush()
                self._poll_tick = 0  # Force immediate state refresh on next poll
                return True
            except (serial.SerialException, ValueError) as e:
                log.error(f"Serial write error: {e}")
                return False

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
                    self.state["freq_hz"] = self._civ_bcd_to_hz(m.group(1)) if spec.get("bcd_freq") else int(m.group(1))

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
                    raw_val = int(m.group(1).replace(" ", "")) if spec.get("bcd_val") else int(m.group(1))
                    self.state["s_meter_raw"] = raw_val
                    self.state["s_meter_dbm"] = round(-127 + (raw_val / 255.0) * 114, 1)

        if "tx_status" in self.read_cmds:
            spec = self.read_cmds["tx_status"]
            resp = self._transact(spec["send"])
            if resp:
                m = re.match(spec["match"], resp)
                if m:
                    self.state["tx"] = m.group(1) != "0"

        self._poll_tick += 1
        if self.state.get("tx"):
            for key, state_key in [("po_meter", "po_raw"), ("swr_meter", "swr_raw"), ("alc_meter", "alc_raw")]:
                if key in self.read_cmds:
                    spec = self.read_cmds[key]
                    resp = self._transact(spec["send"])
                    if resp:
                        m = re.match(spec["match"], resp)
                        if m:
                            raw_str = m.group(1).replace(" ", "") if spec.get("bcd_val") else m.group(1)
                            self.state[state_key] = int(raw_str)
        secondary = [
            ("freq_vfo_b", "freq_b_hz", False),
            ("rf_power", "rf_power", False),
            ("af_gain", "af_gain", False),
            ("rf_gain", "rf_gain", False),
            ("nb_status", "nb", True),
            ("nr_status", "nr", True),
        ]
        key, state_key, is_bool = secondary[self._poll_tick % len(secondary)]
        if key in self.read_cmds:
            spec = self.read_cmds[key]
            resp = self._transact(spec["send"])
            if resp:
                m = re.match(spec["match"], resp)
                if m:
                    raw_str = m.group(1).replace(" ", "") if spec.get("bcd_val") else m.group(1)
                    val = int(raw_str)
                    self.state[state_key] = bool(val) if is_bool else val

        self.state["timestamp"] = time.time()
        return self.state

    def set_freq(self, freq_hz: int) -> bool:
        min_hz = int(self.capabilities.get("freq_min_hz", 30000))
        max_hz = int(self.capabilities.get("freq_max_hz", 75000000))
        if not (min_hz <= freq_hz <= max_hz):
            log.warning(f"Rejected out-of-range frequency: {freq_hz} Hz")
            return False
        if self.sim:
            self.state["freq_hz"] = freq_hz
            return True
        tpl = self.write_cmds.get("set_freq_vfo_a")
        if tpl and self.ser:
            cmd = tpl.format(freq_hz=freq_hz, freq_bcd=self._hz_to_civ_bcd(freq_hz))
            if self._write_raw(cmd):
                self.state["freq_hz"] = freq_hz
                return True
        return False

    def set_mode(self, mode_name: str) -> bool:
        mode_upper = mode_name.upper()
        code = self.modes_to_code.get(mode_upper)
        if not code:
            log.warning(f"Unsupported mode '{mode_name}' for {self.state['model']}")
            return False
        if self.sim:
            self.state["mode"] = mode_upper
            return True
        tpl = self.write_cmds.get("set_mode_main")
        if tpl and self.ser:
            cmd = tpl.format(mode_code=code)
            if self._write_raw(cmd):
                self.state["mode"] = mode_upper
                return True
        return False

    def exec_yaml_write(self, action: str, **kwargs: Any) -> bool:
        if self.sim:
            if "watts" in kwargs:
                self.state["rf_power"] = int(kwargs["watts"])
            elif action == "set_af_gain":
                self.state["af_gain"] = int(kwargs["val"])
            elif action == "set_rf_gain":
                self.state["rf_gain"] = int(kwargs["val"])
            elif action == "set_nb":
                self.state["nb"] = bool(int(kwargs["val"]))
            elif action == "set_nr":
                self.state["nr"] = bool(int(kwargs["val"]))
            elif action == "vfo_swap":
                self.state["freq_hz"], self.state["freq_b_hz"] = self.state["freq_b_hz"], self.state["freq_hz"]
            elif action == "vfo_a_to_b":
                self.state["freq_b_hz"] = self.state["freq_hz"]
            elif action == "set_if_shift":
                self.state["if_shift"] = int(kwargs.get("val", 0))
            elif action == "set_notch_off":
                self.state["notch"] = 0
            elif action == "set_notch_freq":
                self.state["notch"] = int(kwargs.get("val", int(kwargs.get("step", 0)) * 10))
            return True

        tpl = self.write_cmds.get(action)
        if tpl and self.ser:
            fmt_kwargs = dict(kwargs)
            if "val" in fmt_kwargs and "{val_bcd}" in tpl:
                fmt_kwargs["val_bcd"] = self._val_to_civ_bcd(int(fmt_kwargs["val"]))
            if "watts" in fmt_kwargs and "{watts_bcd}" in tpl:
                max_w = max(1, int(self.capabilities.get("max_power_watts", 100)))
                scaled = round(int(fmt_kwargs["watts"]) * 255 / max_w)
                fmt_kwargs["watts_bcd"] = self._val_to_civ_bcd(scaled)
            return self._write_raw(tpl.format(**fmt_kwargs))
        return False

    def set_ptt(self, active: bool) -> bool:
        cmd = self.write_cmds.get("ptt_on" if active else "ptt_off")
        if not cmd:
            return False
        if self.sim:
            self.state["tx"] = active
            log.info(f"[SIM] PTT -> {'ON (KEYED)' if active else 'OFF (RX)'}")
            return True
        if self.ser and self._write_raw(cmd):
            self.state["tx"] = active
            log.info(f"PTT -> {'ON (KEYED)' if active else 'OFF (RX)'}")
            return True
        return False

class WaveDeckDaemon:
    """Manages WebSocket clients, broadcasts rig + SDR streams, and enforces watchdogs."""

    def __init__(self, driver: RigDriver, sdr: Optional[SDREngine] = None, audio: Optional[AudioEngine] = None, host: str = "127.0.0.1", port: int = 8765):
        self.driver = driver
        self.sdr = sdr
        self.audio = audio
        self.host = host
        self.port = port
        self.clients: Set[Any] = set()
        self.audio_stream_clients: Set[Any] = set()
        self.tx_owner: Optional[Any] = None
        self.tx_started_at: Optional[float] = None
        self.tx_last_heartbeat: Optional[float] = None
        self.tx_require_heartbeat: bool = False
        self.tx_heartbeat_timeout: float = 3.0
        self.tx_max_duration: float = 180.0
        self.ui_clients: Set[Any] = set()
        self._idle_task: Optional[asyncio.Task] = None
        self._stop_event: Optional[asyncio.Event] = None
        self.rigctl = RigctlBridge(driver, host=host, port=4532)

    async def broadcast_json(self, event_type: str, data: Dict[str, Any]) -> None:
        if not self.clients:
            return
        msg = json.dumps({"v": 1, "event": event_type, "data": data})
        await asyncio.gather(*(client.send(msg) for client in list(self.clients)), return_exceptions=True)

    async def broadcast_bytes(self, payload: bytes) -> None:
        if not self.clients:
            return
        await asyncio.gather(*(client.send(payload) for client in list(self.clients)), return_exceptions=True)

    async def handle_client(self, ws: Any) -> None:
        self.clients.add(ws)
        peer = getattr(ws, "remote_address", "client")
        log.info(f"UI/Plugin connected: {peer} (active clients: {len(self.clients)})")
        await ws.send(json.dumps({
            "v": 1,
            "event": "bus.hello",
            "data": {
                "schema_version": "1.0",
                "app": "WaveDeck OS",
                "sdr_active": bool(self.sdr),
                "audio_active": bool(self.audio),
            },
        }))
        await ws.send(json.dumps({"v": 1, "event": "rig.state", "data": self.driver.state}))
        try:
            async for raw_msg in ws:
                if isinstance(raw_msg, bytes):
                    if (
                        len(raw_msg) > 8
                        and int.from_bytes(raw_msg[:4], "little") == TX_AUDIO_MAGIC
                        and self.audio
                        and self.driver.state.get("tx")
                        and self.tx_owner == ws
                    ):
                        self.audio.write_tx_pcm(raw_msg[8:])
                    continue
                try:
                    msg = json.loads(raw_msg)
                except json.JSONDecodeError:
                    continue
                cmd = msg.get("cmd", "").upper()
                if cmd == "SET_FREQ" and "freq_hz" in msg:
                    new_f = int(msg["freq_hz"])
                    if self.driver.set_freq(new_f) and self.sdr:
                        self.sdr.set_center_freq(new_f)
                elif cmd == "SET_MODE" and "mode" in msg:
                    self.driver.set_mode(str(msg["mode"]))
                elif cmd == "SET_SDR_GAIN" and "gain_db" in msg and self.sdr:
                    self.sdr.set_gain(float(msg["gain_db"]), persist=True)
                elif cmd == "PTT" and "tx" in msg:
                    want_tx = bool(msg["tx"])
                    now = time.monotonic()
                    if self.sdr:
                        self.sdr.tx_muted = want_tx
                    if want_tx:
                        if not self.driver.state.get("tx"):
                            await self.broadcast_json("rig.tx_pre", {"if_output": self.driver.state["if_output"]})
                            self.tx_started_at = now
                        self.tx_owner = ws
                        self.tx_last_heartbeat = now
                        self.tx_require_heartbeat = bool(msg.get("heartbeat", False))
                    else:
                        self.tx_owner = None
                        self.tx_started_at = None
                        self.tx_last_heartbeat = None
                        self.tx_require_heartbeat = False
                        if self.audio:
                            self.audio.stop_tx_playback()
                    self.driver.set_ptt(want_tx)
                elif cmd == "RIG_ACTION" and "action" in msg:
                    act = str(msg["action"])
                    params = {k: v for k, v in msg.items() if k not in ("cmd", "action")}
                    self.driver.exec_yaml_write(act, **params)
                elif cmd == "PUBLISH" and "event" in msg:
                    await self.broadcast_json(str(msg["event"]), msg.get("data", {}))
                elif cmd == "UI_HELLO":
                    self.ui_clients.add(ws)
                    if self._idle_task and not self._idle_task.done(): self._idle_task.cancel()
                elif cmd == "SHUTDOWN":
                    log.info("Shutdown requested by UI — releasing hardware...")
                    if self.driver.state.get("tx"): self.driver.set_ptt(False)
                    await self.broadcast_json("bus.shutdown", {"reason": "user"})
                    if os.name == "nt":
                        stop_bat = Path(__file__).resolve().parent.parent / "launchers" / "stop_wavedeck.bat"
                        if stop_bat.exists():
                            subprocess.Popen(["cmd.exe", "/c", str(stop_bat)], creationflags=subprocess.CREATE_NO_WINDOW)
                    if self._stop_event: self._stop_event.set()
                    return
                elif cmd == "GET_SETUP":
                    await ws.send(json.dumps({"v": 1, "event": "setup.info", "data": get_setup_payload()}))
                elif cmd == "SAVE_SETUP" and "config" in msg:
                    saved = save_station_config(msg["config"])
                    if saved.get("rigctld_enabled", True):
                        await self.rigctl.start()
                    else:
                        await self.rigctl.stop()
                    await self.broadcast_json("setup.saved", {"config": saved})
                elif cmd == "AUDIO_STREAM":
                    if bool(msg.get("enabled", False)):
                        self.audio_stream_clients.add(ws)
                    else:
                        self.audio_stream_clients.discard(ws)
                    if self.audio:
                        self.audio.pcm_streaming = bool(self.audio_stream_clients)
                elif cmd == "PING":
                    if self.driver.state.get("tx") and self.tx_owner == ws:
                        self.tx_last_heartbeat = time.monotonic()
                    await ws.send(json.dumps({"event": "PONG", "ts": time.time()}))
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            self.clients.discard(ws)
            self.audio_stream_clients.discard(ws)
            if self.audio:
                self.audio.pcm_streaming = bool(self.audio_stream_clients)
            was_ui = ws in self.ui_clients
            self.ui_clients.discard(ws)
            if was_ui and not self.ui_clients and self._stop_event and not self._stop_event.is_set():
                if self._idle_task and not self._idle_task.done(): self._idle_task.cancel()
                self._idle_task = asyncio.create_task(self._auto_idle_exit(60.0))
            log.info(f"Client disconnected: {peer} (active clients: {len(self.clients)})")
            if self.driver.state.get("tx") and (self.tx_owner == ws or len(self.clients) == 0):
                log.warning("WATCHDOG TRIGGERED: Transmitting client disconnected — forcing PTT OFF!")
                self.driver.set_ptt(False)
                if self.sdr:
                    self.sdr.tx_muted = False
                self.tx_owner = None
                self.tx_started_at = None
                self.tx_last_heartbeat = None
                self.tx_require_heartbeat = False
                await self.broadcast_json("rig.state", self.driver.state)

    async def _auto_idle_exit(self, sec: float = 60.0) -> None:
        try:
            await asyncio.sleep(sec)
            if not self.ui_clients and not self.driver.state.get('tx') and self._stop_event:
                log.info('No active browser UI tabs — auto-releasing hardware.')
                self._stop_event.set()
        except asyncio.CancelledError:
            pass

    async def _enforce_tx_watchdogs(self) -> None:
        if not self.driver.state.get("tx"):
            return
        now = time.monotonic()
        reason = None
        if self.tx_require_heartbeat and self.tx_last_heartbeat is not None:
            if (now - self.tx_last_heartbeat) > self.tx_heartbeat_timeout:
                reason = f"TX heartbeat timeout ({self.tx_heartbeat_timeout:.1f}s without PING)"
        if not reason and self.tx_started_at is not None:
            if (now - self.tx_started_at) > self.tx_max_duration:
                reason = f"Max TX duration exceeded ({self.tx_max_duration:.0f}s TOT limit)"
        if reason:
            log.warning(f"WATCHDOG TRIGGERED: {reason} — forcing PTT OFF!")
            self.driver.set_ptt(False)
            if self.audio:
                self.audio.stop_tx_playback()
            if self.sdr:
                self.sdr.tx_muted = False
            self.tx_owner = None
            self.tx_started_at = None
            self.tx_last_heartbeat = None
            self.tx_require_heartbeat = False
            await self.broadcast_json("rig.watchdog", {"reason": reason})
            await self.broadcast_json("rig.state", self.driver.state)

    async def poll_loop(self) -> None:
        while True:
            await self._enforce_tx_watchdogs()
            state = await asyncio.to_thread(self.driver.poll)
            if self.audio:
                state["audio_rx_db"] = self.audio.rx_db
            if self.sdr:
                self.sdr.set_center_freq(state["freq_hz"])
                self.sdr.tx_muted = bool(state.get("tx", False))
                state["sdr_gain_db"] = self.sdr.gain_db
                state["sdr_band"] = self.sdr.current_band
            await self.broadcast_json("rig.state", state)
            await asyncio.sleep(0.075)

    async def audio_loop(self) -> None:
        if not self.audio:
            return
        while True:
            if self.clients:
                frame = await asyncio.to_thread(self.audio.read_frame_bytes)
                await self.broadcast_bytes(frame)
                if self.audio_stream_clients:
                    pcm_frame = await asyncio.to_thread(self.audio.read_pcm_bytes)
                    if pcm_frame:
                        for c in list(self.audio_stream_clients):
                            try:
                                await c.send(pcm_frame)
                            except Exception:
                                pass
            await asyncio.sleep(1.0 / 15.0)

    async def sdr_loop(self) -> None:
        if not self.sdr:
            return
        while True:
            if self.clients:
                frame = await asyncio.to_thread(self.sdr.read_frame_bytes)
                await self.broadcast_bytes(frame)
            await asyncio.sleep(1.0 / 30.0)

    async def run(self) -> None:
        self.driver.connect()
        if self.sdr:
            self.sdr.set_center_freq(self.driver.state["freq_hz"])
            self.sdr.start()
        if self.audio:
            self.audio.start()
        ui_dir = str(Path(__file__).resolve().parent.parent / "ui")
        handler = functools.partial(SimpleHTTPRequestHandler, directory=ui_dir)
        httpd = ThreadingHTTPServer((self.host, 8080), handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        log.info(f"WaveDeck Cockpit UI serving on http://{self.host}:8080")
        if getattr(self, "rigctld_enabled", True):
            await self.rigctl.start()
        else:
            log.info("Hamlib rigctld bridge disabled by config/CLI")
        log.info(f"WaveDeck Event Bus listening on ws://{self.host}:{self.port}")
        self._stop_event = asyncio.Event()
        try:
            async with websockets.serve(self.handle_client, self.host, self.port):
                tasks = [asyncio.create_task(self.poll_loop())]
                if self.sdr:
                    tasks.append(asyncio.create_task(self.sdr_loop()))
                if self.audio:
                    tasks.append(asyncio.create_task(self.audio_loop()))
                await self._stop_event.wait()
                for t in tasks: t.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
        finally:
            await self.rigctl.stop()
            if self.audio:
                self.audio.stop()
            if self.sdr:
                self.sdr.stop()
            self.driver.close()

def main() -> None:
    parser = argparse.ArgumentParser(description="WaveDeck OS Core Radio & SDR Daemon")
    parser.add_argument("--rig", default="rigs/ftdx10.yaml", help="Path to YAML rig profile")
    parser.add_argument("--port", default=None, help="Override serial port (e.g. /dev/ttyUSB0)")
    parser.add_argument("--sim", action="store_true", help="Run in hardware-free simulation mode")
    parser.add_argument("--no-sdr", action="store_true", help="Disable SDR spectrum engine")
    parser.add_argument("--no-rigctld", action="store_true", help="Disable built-in rigctld TCP bridge (127.0.0.1:4532)")
    parser.add_argument("--sdr-driver", default="sdrplay", help="SoapySDR driver name (default: sdrplay)")
    parser.add_argument("--trace", default=None, help="Log raw CAT traffic to a diagnostic file")
    parser.add_argument("--host", default="127.0.0.1", help="WebSocket bind host")
    parser.add_argument("--ws-port", type=int, default=8765, help="WebSocket bind port")
    args = parser.parse_args()
    saved_cfg = load_station_config()
    if "--rig" not in sys.argv and saved_cfg.get("rig_profile"):
        args.rig = saved_cfg["rig_profile"]
    if "--port" not in sys.argv and saved_cfg.get("serial_port"):
        args.port = saved_cfg["serial_port"]
    if "--sim" not in sys.argv and saved_cfg.get("sim_mode"):
        args.sim = True
    if "--sdr-driver" not in sys.argv and saved_cfg.get("sdr_driver"):
        if saved_cfg["sdr_driver"] == "none":
            args.no_sdr = True
        else:
            args.sdr_driver = saved_cfg["sdr_driver"]

    trace_path = Path(args.trace) if args.trace else None
    driver = RigDriver(Path(args.rig), port_override=args.port, sim=args.sim, trace_file=trace_path)
    sdr = None if args.no_sdr else SDREngine(driver_name=args.sdr_driver, sim=args.sim)
    audio_cfg = driver.profile.get("audio", {})
    audio = AudioEngine(device_match=audio_cfg.get("device_match", "USB AUDIO  CODEC"), sample_rate=int(audio_cfg.get("sample_rate", 48000)), sim=args.sim)
    daemon = WaveDeckDaemon(driver, sdr=sdr, audio=audio, host=args.host, port=args.ws_port)
    daemon.rigctld_enabled = False if args.no_rigctld else bool(saved_cfg.get("rigctld_enabled", True))
    try:
        asyncio.run(daemon.run())
    except KeyboardInterrupt:
        log.info("Shutting down WaveDeck OS daemon cleanly...")

if __name__ == "__main__":
    main()
