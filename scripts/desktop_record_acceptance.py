# -*- coding: utf-8 -*-
"""Acceptance: desktop screen recording (clip + start/stop) through MCP."""
from __future__ import annotations
import json, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLIP = (ROOT / "tmp" / "r70_rec_accept.mkv").resolve()
REGION = (ROOT / "tmp" / "r70_rec_region.mkv").resolve()
LONG = (ROOT / "tmp" / "r70_rec_long.ts").resolve()
for p in (CLIP, REGION, LONG):
    try:
        p.unlink()
    except Exception:
        pass
CALLS = [
    ["desktop_record", {"action": "clip", "path": str(CLIP),
                        "seconds": 3, "fps": 10}],
    ["desktop_record", {"action": "clip", "path": str(REGION),
                        "seconds": 2, "fps": 10, "x": 100, "y": 100,
                        "width": 640, "height": 480}],
    ["desktop_record", {"action": "start", "path": str(LONG), "fps": 10}],
    ["__sleep__", {"seconds": 5}],
    ["desktop_record", {"action": "status"}],
    ["desktop_record", {"action": "stop"}],
]
cmd = [sys.executable, "-u", str(ROOT / "scripts" / "mcp_external_client.py"),
       str(ROOT / "configs" / "mcp_desktop.json"), "--multi",
       json.dumps(CALLS, ensure_ascii=False)]
p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                   encoding="utf-8", errors="replace", timeout=240)
try:
    d = json.loads(p.stdout)
except Exception:
    d = {"ok": False, "raw": (p.stdout or "")[-1200:],
         "stderr": (p.stderr or "")[-600:]}

def inner(call):
    try:
        res = call.get("result")
        if isinstance(res, str):
            return json.loads(res or "{}")
        txt = ((res or {}).get("content") or [{}])[0].get("text")
        return json.loads(txt or "{}")
    except Exception:
        return {}

rows = [inner(x) for x in (d.get("calls") or [])]
clip = rows[0] if len(rows) > 0 else {}
region = rows[1] if len(rows) > 1 else {}
start = rows[2] if len(rows) > 2 else {}
status = rows[3] if len(rows) > 3 else {}
stop = rows[4] if len(rows) > 4 else {}
clip_bytes = CLIP.stat().st_size if CLIP.is_file() else 0
region_bytes = REGION.stat().st_size if REGION.is_file() else 0
long_path = Path(str(stop.get("path") or start.get("path") or LONG))
long_bytes = long_path.stat().st_size if long_path.is_file() else 0
out = {"ok": bool(d.get("ok")) and bool(clip.get("ok")) and clip_bytes > 20000
       and bool(region.get("ok")) and region_bytes > 5000
       and bool(start.get("ok")) and bool(status.get("recording"))
       and bool(stop.get("ok")) and long_bytes > 20000,
       "clip_ok": clip.get("ok"), "clip_bytes": clip_bytes,
       "region_ok": region.get("ok"), "region_bytes": region_bytes,
       "start_ok": start.get("ok"),
       "status_recording": status.get("recording"),
       "stop_ok": stop.get("ok"), "long_path": str(long_path),
       "long_bytes": long_bytes}
(ROOT / "docs" / "reports" / "desktop_record_acceptance_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: out[k] for k in ("ok", "clip_bytes", "region_bytes",
                                     "status_recording", "long_bytes")},
                 ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
