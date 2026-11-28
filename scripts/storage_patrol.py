# -*- coding: utf-8 -*-
"""Storage consistency patrol: run checks every interval for duration."""
from __future__ import annotations
import json, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DURATION = int(sys.argv[1] if len(sys.argv) > 1 else 120)
INTERVAL = int(sys.argv[2] if len(sys.argv) > 2 else 20)
OUT = ROOT / "dgtf_memory" / "autonomy" / "storage_patrol.jsonl"

samples = []
end = time.time() + DURATION
while time.time() < end:
    p = subprocess.run([sys.executable, str(ROOT / "scripts" /
                        "storage_consistency_check.py")],
                       cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=60)
    try:
        d = json.loads((ROOT / "docs" / "reports" /
                        "storage_consistency_20261129.json").read_text(
                            encoding="utf-8"))
    except Exception:  # noqa: BLE001
        d = {"ok": False, "error": "report_unreadable"}
    row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ok": bool(d.get("ok")),
           "goals": (d.get("goals") or {}).get("count"),
           "memory": (d.get("memory") or {}).get("lines"),
           "audit": (d.get("audit") or {}).get("rows")}
    samples.append(row)
    print(json.dumps(row, ensure_ascii=False), flush=True)
    time.sleep(INTERVAL)

out = {"schema": "meta_dgtf.storage_patrol.v1", "samples": len(samples),
       "ok_samples": sum(1 for x in samples if x["ok"]),
       "ok": bool(samples) and all(x["ok"] for x in samples),
       "rows": samples}
(ROOT / "docs" / "reports" / "storage_patrol_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: out[k] for k in ("ok", "samples", "ok_samples")},
                 ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
