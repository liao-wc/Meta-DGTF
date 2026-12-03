# -*- coding: utf-8 -*-
import argparse, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import hybrid_dispatch  # noqa: E402
ap = argparse.ArgumentParser()
ap.add_argument("--kind", choices=("desktop", "file"), default="desktop")
ap.add_argument("--fail-mcp", action="store_true")
a = ap.parse_args()
r = (hybrid_dispatch.run_file(force_mcp_fail=a.fail_mcp)
     if a.kind == "file" else hybrid_dispatch.run())
cleanup = {}
try:
    import subprocess as _sp
    _cp = _sp.run([sys.executable, "-u", str(ROOT / "scripts" /
                                            "sa_cleanup.py")],
                  cwd=str(ROOT), capture_output=True, text=True,
                  encoding="utf-8", errors="replace", timeout=60)
    cleanup = json.loads((_cp.stdout or "{}").strip().splitlines()[-1] or "{}")
except Exception:  # noqa: BLE001
    cleanup = {"ok": False}
print(json.dumps({"ok": r["ok"], "kind": r.get("kind", "desktop"),
                  "task_id": r["task_id"],
                  "det": r["deterministic"].get("verdict"),
                  "cloud": r["cloud"].get("verdict"),
                  "reassigned": r["deterministic"].get("reassigned"),
                  "cloud_tokens": (r["cloud"].get("usage") or {}).get(
                      "total_tokens"),
                  "cleanup": cleanup}, ensure_ascii=False))
raise SystemExit(0 if r["ok"] else 1)
