# -*- coding: utf-8 -*-
"""Acceptance: closed-loop verification for core operations."""
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.arch import action_governor as ag  # noqa: E402

TARGET = ROOT / "tmp" / "closed_loop_accept.txt"
TOKEN = "CLOSED_LOOP_OK"
try:
    TARGET.unlink()
except Exception:
    pass
ctx = {"permission": "danger-full-access", "root": str(ROOT),
       "session_id": "closed-loop-accept"}
r1 = ag.handle("写入文件 tmp/closed_loop_accept.txt，内容 " + TOKEN, ctx)
ev1 = (r1 or {}).get("evidence") or []
v1 = bool(ev1) and ev1[0].get("verified") is True
disk = TARGET.read_text(encoding="utf-8", errors="replace") if TARGET.is_file() else ""
r2 = ag.handle('用终端运行 python -c "print(\'CLOSED_LOOP_CMD\')"', ctx)
ev2 = (r2 or {}).get("evidence") or []
v2 = bool(ev2) and ev2[0].get("verified") is True
out = {"ok": bool((r1 or {}).get("ok")) and bool((r2 or {}).get("ok"))
       and v1 and v2 and disk == TOKEN,
       "file_write_ok": bool((r1 or {}).get("ok")),
       "file_write_verified": v1, "disk": disk,
       "cmd_ok": bool((r2 or {}).get("ok")),
       "cmd_verified": v2,
       "cmd_answer": str((r2 or {}).get("answer") or "")[:200]}
(ROOT / "docs" / "reports" / "closed_loop_acceptance_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: out[k] for k in ("ok", "file_write_verified",
                                     "cmd_verified", "disk")},
                 ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
