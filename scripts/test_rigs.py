#!/usr/bin/env python3
"""Validate all YAML rig profiles and protocol formatters in simulation mode."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "core"))

from wavedeckd import RigDriver


def main() -> None:
    rigs = sorted((ROOT / "rigs").glob("*.yaml"))
    assert rigs, "No rig YAML profiles found in rigs/"

    for p in rigs:
        drv = RigDriver(str(p), sim=True)
        min_hz = int(drv.capabilities["freq_min_hz"])
        max_hz = int(drv.capabilities["freq_max_hz"])
        test_hz = 14074000 if (min_hz <= 14074000 <= max_hz) else 144174000
        assert drv.set_freq(test_hz), f"set_freq failed for {p.name}"
        assert drv.set_mode("USB"), f"set_mode failed for {p.name}"
        assert drv.exec_yaml_write("set_rf_power", watts=10), f"set_rf_power failed for {p.name}"

    # Verify formatted CI-V BCD strings directly
    ic7300 = RigDriver(str(ROOT / "rigs" / "ic7300.yaml"), sim=True)
    assert ic7300.write_cmds["set_rf_power"].format(civ="94", watts_bcd=ic7300._val_to_civ_bcd(255)) == "FE FE 94 E0 14 0A 02 55 FD"
    assert ic7300.write_cmds["set_af_gain"].format(civ="94", val_bcd=ic7300._val_to_civ_bcd(128)) == "FE FE 94 E0 14 01 01 28 FD"

    print(f"All {len(rigs)} rig profiles and CI-V BCD formatters passed!")


if __name__ == "__main__":
    main()
