#!/usr/bin/env python3
"""WaveDeck OS — Declarative YAML Rig Profile Loader with `extends` & `{civ}` expansion."""

from pathlib import Path
from typing import Any, Dict
import yaml


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = deep_merge(merged[k], v)
        else:
            merged[k] = v
    return merged


def _interpolate_civ(obj: Any, civ_addr: str) -> Any:
    if isinstance(obj, str):
        return obj.replace("{civ}", civ_addr)
    if isinstance(obj, dict):
        return {k: _interpolate_civ(v, civ_addr) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_interpolate_civ(item, civ_addr) for item in obj]
    return obj


def load_rig_profile(profile_path: Path) -> Dict[str, Any]:
    path = Path(profile_path).resolve()
    data: Dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    parent_rel = data.pop("extends", None)
    if parent_rel:
        parent_path = (path.parent / parent_rel).resolve()
        parent_data = load_rig_profile(parent_path)
        parent_data.pop("is_base", None)
        data = deep_merge(parent_data, data)

    if not data.get("is_base"):
        civ_addr = str(data.get("transport", {}).get("civ_address", "")).strip().upper()
        if civ_addr:
            data = _interpolate_civ(data, civ_addr)

    return data
