# -*- coding: utf-8 -*-
"""Health patrol: sample /api/health every interval for duration."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
CTX = ssl._create_unverified_context()
DUR = int(sys.argv[1] if len(sys.argv) > 1 else 300)
IV = int(sys.argv[2] if len(sys.argv) > 2 else 15)
rows = []
end = time.time() + DUR
while time.time() < end:
    try:
        with urllib.request.urlopen(
                "https://127.0.0.1:8765/api/health?t=" + TOKEN,
                context=CTX, timeout=20) as r:
            h = json.loads(r.read().decode())
        row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "ok": bool(h.get("ok")),
               "version": (h.get("app") or {}).get("version"),
               "warnings": h.get("warnings") or [],
               "storage": h.get("storage_consistency") or {},
               "bg_errors": h.get("bg_errors") or {}}
    except Exception as exc:  # noqa: BLE001
        row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ok": False,
               "error": type(exc).__name__ + ": " + str(exc)[:200]}
    rows.append(row)
    print(json.dumps({k: row.get(k) for k in ("ok", "version", "warnings")},
                     ensure_ascii=False), flush=True)
    time.sleep(IV)
ok = bool(rows) and all(
    x.get("ok") and not x.get("warnings")
    and (x.get("storage") or {}).get("ok") is not False
    and (x.get("bg_errors") or {}).get("ok") is not False for x in rows)
out = {"ok": ok, "samples": len(rows),
       "versions": sorted({x.get("version") for x in rows}),
       "last": rows[-3:] if rows else []}
(ROOT / "docs" / "reports" / "health_patrol_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({"ok": ok, "samples": len(rows), "versions": out["versions"]},
                 ensure_ascii=False))
raise SystemExit(0 if ok else 1)
