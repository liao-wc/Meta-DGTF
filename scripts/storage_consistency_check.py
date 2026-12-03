# -*- coding: utf-8 -*-
"""Storage consistency: goals / memory / lesson index / audit chain."""
from __future__ import annotations
import json, ssl, sys, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

out = {}

gp = ROOT / "dgtf_memory" / "autonomy" / "goals.json"
try:
    gd = json.loads(gp.read_text(encoding="utf-8"))
    goals = gd.get("goals") or []
    ids = [str(g.get("id") or "") for g in goals]
    out["goals"] = {
        "ok": bool(goals) and all(ids) and len(ids) == len(set(ids)),
        "count": len(goals), "unique_ids": len(set(ids)),
        "statuses": {s: sum(1 for g in goals if g.get("status") == s)
                     for s in ("pending", "active", "done", "failed",
                               "blocked")}}
except Exception as exc:  # noqa: BLE001
    out["goals"] = {"ok": False, "error": str(exc)[:200]}

mp = ROOT / "dgtf_memory" / "autonomy" / "memory.jsonl"
try:
    lines = [x for x in mp.read_text(encoding="utf-8", errors="replace").splitlines()
             if x.strip()]
    valid = 0
    for line in lines:
        try:
            json.loads(line); valid += 1
        except Exception:
            pass
    out["memory"] = {"ok": bool(lines) and valid == len(lines),
                     "lines": len(lines), "valid": valid}
except Exception as exc:  # noqa: BLE001
    out["memory"] = {"ok": False, "error": str(exc)[:200]}

lp = ROOT / "dgtf_memory" / "autonomy" / "lesson_index.jsonl"
try:
    if lp.is_file():
        rows = [json.loads(x) for x in lp.read_text(
            encoding="utf-8", errors="replace").splitlines() if x.strip()]
        out["lesson_index"] = {"ok": True, "count": len(rows)}
    else:
        out["lesson_index"] = {"ok": True, "count": 0}
except Exception as exc:  # noqa: BLE001
    out["lesson_index"] = {"ok": False, "error": str(exc)[:200]}

try:
    from dgtf_engine.sa.arch import action_governor as ag
    v = ag.verify_audit()
    out["audit"] = {"ok": bool(v.get("ok")), "rows": v.get("rows"),
                    "broken": v.get("broken")}
except Exception as exc:  # noqa: BLE001
    out["audit"] = {"ok": False, "error": str(exc)[:200]}

try:
    token = (ROOT / "dgtf_memory" / ".access_token").read_text(
        encoding="utf-8").strip()
    ctx = ssl._create_unverified_context()
    with urllib.request.urlopen("https://127.0.0.1:8765/api/health?t=" + token,
                                context=ctx, timeout=20) as r:
        h = json.loads(r.read().decode())
    out["app"] = {"ok": bool(h.get("ok")), "warnings": h.get("warnings")}
except Exception as exc:  # noqa: BLE001
    out["app"] = {"ok": False, "error": str(exc)[:200]}

out["ok"] = all(v.get("ok") for v in out.values())
dst = ROOT / "docs" / "reports" / "storage_consistency_20261129.json"
dst.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
(ROOT / "docs" / "reports" / "storage_consistency_latest.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(out, ensure_ascii=False, indent=1)[:4000])
raise SystemExit(0 if out["ok"] else 1)
