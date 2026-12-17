# -*- coding: utf-8 -*-
"""SA run trace 导出纯函数/幂等性/脱敏判据（可独立离线跑）。"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_engine.sa import run_trace  # noqa: E402

checks = []


def ck(name, cond, detail=""):
    checks.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)) if not cond else ""))


def main() -> int:
    run = {
        "id": "sa-trace-test-0001",
        "task": "敏感任务原文不应进入 trace",
        "status": "done",
        "created": 1000.0,
        "finished_at": 1002.5,
        "stop_reason": "ok",
        "backend": "local_hybrid",
        "owner": "backend_dispatch",
        "mode": "auto",
        "mandate": {"mandate_id": "mandate-abc", "source": "app"},
        "attempts": [{"backend": "local_hybrid", "ok": True, "ms": 1200,
                      "note": "本地混合"}],
        "dispatch_events": [{"type": "tool_result", "tool": "read_file",
                             "ok": True, "phase": "1"}],
    }
    t = run_trace.build_trace(run)
    ck("schema", t.get("schema") == "dgtf.sa.trace.v1")
    ck("trace_id_len", len(str(t.get("trace_id") or "")) == 32)
    ck("run_span", any(s.get("name") == "agent.run" for s in t.get("spans") or []))
    ck("attempt_span", any(s.get("name") == "agent.attempt" for s in t.get("spans") or []))
    ck("tool_span", any(str(s.get("name") or "").startswith("tool.") for s in t.get("spans") or []))
    attrs = (t.get("spans") or [{}])[0].get("attributes") or {}
    ck("otel_attrs", attrs.get("gen_ai.operation.name") == "invoke_agent"
       and attrs.get("gen_ai.system") == "meta_dgtf")
    ck("duration", abs(float(t.get("duration_ms") or 0) - 2500.0) < 1.0, t.get("duration_ms"))
    raw = json.dumps(t, ensure_ascii=False)
    ck("no_raw_task", "敏感任务原文不应进入 trace" not in raw)
    ck("task_hash", len(str(t.get("task_sha256") or "")) == 16)

    with tempfile.TemporaryDirectory() as td:
        r1 = run_trace.export_trace(run, root=td)
        r2 = run_trace.export_trace(run, root=td)
        ck("export_written", r1.get("ok") and r1.get("written") is True, r1)
        ck("export_idempotent", r2.get("ok") and r2.get("written") is False
           and r2.get("duplicate") is True, r2)
        p = Path(td) / run_trace.TRACE_REL
        ck("trace_file_lines", p.is_file() and len(p.read_text(encoding="utf-8").splitlines()) == 1)
        got = run_trace.read_traces(root=td, limit=5)
        ck("read_traces", got.get("ok") and got.get("total") == 1
           and got["traces"][0]["run_id"] == "sa-trace-test-0001", got.get("total"))
        ck("summary", (got.get("summary") or {}).get("avg_duration_ms") == 2500.0,
           got.get("summary"))

    n_fail = sum(1 for _, ok, _ in checks if not ok)
    print("TOTAL %d PASS %d FAIL %d sa_run_trace" %
          (len(checks), len(checks) - n_fail, n_fail))
    return 1 if n_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
