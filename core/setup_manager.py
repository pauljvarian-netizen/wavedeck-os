#!/usr/bin/env python3
"""WaveDeck OS — Station & Hardware Auto-Discovery / Config Manager."""

import json
from pathlib import Path
from typing import Any, Dict, List

from rig_loader import load_rig_profile

try:
    from serial.tools import list_ports
except ImportError:
    list_ports = None

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "config" / "station.json"
RIGS_DIR = ROOT_DIR / "rigs"

DEFAULT_CONFIG: Dict[str, Any] = {
    "rig_profile": "rigs/ftdx10.yaml",
    "serial_port": "",
    "sdr_driver": "sdrplay",
    "sim_mode": False,
    "callsign": "N0CALL",
    "grid": "FN31",
    "rigctld_enabled": True,
}

def load_station_config() -> Dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    try:
        if CONFIG_PATH.exists():
            data = json.loads(CONFIG_PATH.read_text())
            if isinstance(data, dict):
                cfg.update(data)
    except Exception:
        pass
    return cfg

def save_station_config(updates: Dict[str, Any]) -> Dict[str, Any]:
    cfg = load_station_config()
    for k in DEFAULT_CONFIG:
        if k in updates:
            cfg[k] = updates[k]
    cfg["callsign"] = str(cfg.get("callsign", "N0CALL")).strip().upper() or "N0CALL"
    cfg["grid"] = str(cfg.get("grid", "FN31")).strip().upper() or "FN31"
    cfg["sim_mode"] = bool(cfg.get("sim_mode", False))
    cfg["rigctld_enabled"] = bool(cfg.get("rigctld_enabled", True))
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, sort_keys=True))
    return cfg

def scan_rigs() -> List[Dict[str, str]]:
    rigs: List[Dict[str, str]] = []
    for p in sorted(RIGS_DIR.glob("*.yaml")):
        label = p.stem.upper()
        try:
            doc = load_rig_profile(p)
            meta = doc.get("meta", {})
            mfg = meta.get("manufacturer", "")
            mdl = meta.get("model", "")
            if mfg or mdl:
                label = f"{mfg} {mdl}".strip()
        except Exception:
            pass
        rigs.append({"path": f"rigs/{p.name}", "label": label})
    return rigs

def scan_serial_ports() -> List[Dict[str, str]]:
    ports: List[Dict[str, str]] = []
    if list_ports is None:
        return ports
    try:
        for p in sorted(list_ports.comports(), key=lambda x: x.device):
            desc = p.description if p.description and p.description != "n/a" else "Serial Device"
            ports.append({"device": p.device, "label": f"{p.device} — {desc}"})
    except Exception:
        pass
    return ports

def get_setup_payload() -> Dict[str, Any]:
    return {
        "configured": CONFIG_PATH.exists(),
        "config": load_station_config(),
        "rigs": scan_rigs(),
        "ports": scan_serial_ports(),
    }
