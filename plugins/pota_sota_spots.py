#!/usr/bin/env python3
import os, sys
if sys.stdout is None: sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None: sys.stderr = open(os.devnull, "w", encoding="utf-8")
"""WaveDeck OS Plugin — Live POTA & SOTA Spot Feed Bridge"""

import asyncio, json, logging, urllib.request, websockets

logging.basicConfig(level=logging.INFO, format="%(asctime)s [pota_sota] %(message)s", datefmt="%H:%M:%S")
log = logging.getLogger("pota_sota")

def _fetch_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "WaveDeck-OS/0.8"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.loads(r.read().decode("utf-8", errors="ignore"))

def fetch_live_spots() -> list[dict]:
    out = []
    try:
        for s in (_fetch_json("https://pota.app") or [])[:35]:
            call = str(s.get("activator", "")).strip().upper()
            khz = float(s.get("frequency") or 0)
            if call and khz > 0:
                ref = str(s.get("reference", "")).strip()
                mode = str(s.get("mode", "")).strip().upper()
                out.append({"call": call, "freq_hz": int(round(khz * 1000)), "mode": mode, "source": "POTA", "ref": ref, "text": f"POTA {ref} {mode}".strip()})
    except Exception as e:
        log.debug(f"POTA fetch skipped: {e}")
    try:
        for s in (_fetch_json("https://sota.org.uk") or []):
            call = str(s.get("activatorCallsign", "")).strip().upper()
            mhz = float(s.get("frequency") or 0)
            if call and mhz > 0:
                ref = f"{s.get('associationCode','')}/{s.get('summitCode','')}".strip("/")
                mode = str(s.get("mode", "")).strip().upper()
                out.append({"call": call, "freq_hz": int(round(mhz * 1_000_000)), "mode": mode, "source": "SOTA", "ref": ref, "text": f"SOTA {ref} {mode}".strip()})
    except Exception as e:
        log.debug(f"SOTA fetch skipped: {e}")
    return out

async def run_forever(ws_url: str = "ws://127.0.0.1:8765"):
    while True:
        try:
            async with websockets.connect(ws_url) as ws:
                log.info("Connected to bus — streaming live POTA/SOTA spots")
                while True:
                    spots = await asyncio.to_thread(fetch_live_spots)
                    for sp in spots:
                        await ws.send(json.dumps({"cmd": "PUBLISH", "event": "spot.rf", "data": sp}))
                    await asyncio.sleep(45)
        except Exception as e:
            log.warning(f"Reconnecting in 5s ({e})")
            await asyncio.sleep(5)

if __name__ == "__main__":
    asyncio.run(run_forever())
