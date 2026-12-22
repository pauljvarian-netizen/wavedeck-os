#!/usr/bin/env python3
"""WaveDeck OS — Hamlib rigctld-compatible TCP Bridge (port 4532)"""

import asyncio
import logging
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from wavedeckd import RigDriver

log = logging.getLogger("rigctl_bridge")

# Map WaveDeck normalized modes <-> Hamlib rigctl mode names
TO_RIGCTL_MODE = {
    "USB": "USB",
    "LSB": "LSB",
    "CW-U": "CW",
    "CW-L": "CWR",
    "DATA-U": "PKTUSB",
    "DATA-L": "PKTLSB",
    "RTTY-U": "RTTY",
    "RTTY-L": "RTTYR",
    "AM": "AM",
    "AM-N": "AM",
    "FM": "FM",
    "FM-N": "FM",
    "DATA-FM": "PKTFM",
    "PSK": "PKTUSB",
}

FROM_RIGCTL_MODE = {
    "USB": "USB",
    "LSB": "LSB",
    "CW": "CW-U",
    "CWR": "CW-L",
    "PKTUSB": "DATA-U",
    "PKTLSB": "DATA-L",
    "RTTY": "RTTY-U",
    "RTTYR": "RTTY-L",
    "AM": "AM",
    "FM": "FM",
    "PKTFM": "DATA-FM",
}

class RigctlBridge:
    """Exposes a TCP server speaking the Hamlib rigctld protocol on 127.0.0.1:4532."""

    def __init__(self, driver: "RigDriver", host: str = "127.0.0.1", port: int = 4532):
        self.driver = driver
        self.host = host
        self.port = port
        self.server: Optional[asyncio.AbstractServer] = None
        self._writers = set()

    async def start(self) -> None:
        if self.server is not None:
            return
        self.server = await asyncio.start_server(self._handle_conn, self.host, self.port)
        log.info(f"Hamlib rigctld bridge listening on {self.host}:{self.port}")

    async def stop(self) -> None:
        if self.server is not None:
            self.server.close()
            for w in list(self._writers):
                try:
                    w.close()
                except Exception:
                    pass
            await self.server.wait_closed()
            self.server = None
            log.info(f"Hamlib rigctld bridge stopped on {self.host}:{self.port}")

    async def _handle_conn(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername")
        self._writers.add(writer)
        log.info(f"External app connected to rigctld bridge: {peer}")
        try:
            while not reader.at_eof():
                line = await reader.readline()
                if not line:
                    break
                cmd_str = line.decode("ascii", errors="ignore").strip()
                if not cmd_str:
                    continue
                resp = self._dispatch(cmd_str)
                writer.write(resp.encode("ascii"))
                await writer.drain()
        except (ConnectionResetError, BrokenPipeError):
            pass
        finally:
            self._writers.discard(writer)
            writer.close()
            log.info(f"External app disconnected from rigctld bridge: {peer}")

    def _dispatch(self, raw: str) -> str:
        # Strip optional '+' extended protocol prefix used by newer Hamlib clients
        extended = raw.startswith("+")
        cmd = raw[1:].strip() if extended else raw
        parts = cmd.split()
        op = parts[0] if parts else ""

        if op in ("q", "quit"):
            return ""
        if op == "\\chk_vfo":
            return "CHKVFO 0\n"
        if op == "\\dump_state":
            return "0\n2\n0\n150000.000000 75000000.000000 0x1ff -1 -1 0x3 0xf\n0 0 0 0 0 0 0\n0 0 0 0 0 0 0\n0x1ff 1\n0 0\n0x1ff 2400\n0 0\n0\n0\n0\n0\n0\n0\n0\n0\n0x0\n0x0\n0x0\n0x0\n0x0\n0\n"
        if op in ("v", "\\get_vfo"):
            return "VFOA\n"
        if op in ("V", "\\set_vfo"):
            return "RPRT 0\n"
        if op in ("s", "\\get_split_vfo"):
            return "0\nVFOA\n"
        if op in ("S", "\\set_split_vfo"):
            return "RPRT 0\n"
        if op in ("f", "\\get_freq"):
            return f"{int(self.driver.state['freq_hz'])}\n"
        if op in ("F", "\\set_freq") and len(parts) >= 2:
            ok = self.driver.set_freq(int(float(parts[1])))
            return "RPRT 0\n" if ok else "RPRT -1\n"
        if op in ("m", "\\get_mode"):
            wd_mode = self.driver.state.get("mode", "USB")
            hm_mode = TO_RIGCTL_MODE.get(wd_mode, "USB")
            bw = 500 if "CW" in wd_mode else 2400
            return f"{hm_mode}\n{bw}\n"
        if op in ("M", "\\set_mode") and len(parts) >= 2:
            wd_mode = FROM_RIGCTL_MODE.get(parts[1].upper(), parts[1].upper())
            ok = self.driver.set_mode(wd_mode)
            return "RPRT 0\n" if ok else "RPRT -1\n"
        if op in ("t", "\\get_ptt"):
            return f"{1 if self.driver.state.get('tx') else 0}\n"
        if op in ("T", "\\set_ptt") and len(parts) >= 2:
            ok = self.driver.set_ptt(parts[1] != "0")
            return "RPRT 0\n" if ok else "RPRT -1\n"

        return "RPRT 0\n"
