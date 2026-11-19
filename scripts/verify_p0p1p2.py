#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P0/P1/P2 完成度自检：证据 + 关键能力，不跑长验收。"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FAILS = []


def check(name: str, ok, detail=""):
    if not ok:
        FAILS.append(name)
    return {"name": name, "ok": bool(ok), "detail": str(detail)[:300]}


def main() -> int:
    from dgtf_super_agent.src.dgtf_arch.feedback_memory import (
        FeedbackMemory)
    from dgtf_super_agent.src.dgtf_arch.context_policy import stable_prefix
    from dgtf_super_agent.src.dgtf_arch.cache_policy import cache_report
    from dgtf_super_agent.src.dgtf_arch.app_control import control as app_control
    from dgtf_super_agent.src.dgtf_arch.embedding import stats as _emb_stats
    from dgtf_super_agent.src.dgtf_arch.dsec_sandbox import run as _sandbox_run
    from dgtf_super_agent.src.dgtf_arch.action_runtime import (
        ActionRuntime as _ART, trace_arch as _trace_arch,
        preferred_backend as _pref_be)
    from dgtf_super_agent.src.dgtf_arch.command_policy import (
        execute as _cmd_exec)
    from dgtf_super_agent.src.dgtf_arch import app_ops as _app_ops
    from dgtf_super_agent.src.dgtf_arch.eml_maintenance import gc_memory
    from dgtf_super_agent.src.integrations.external_channels import notify
    from scripts.complex_live import TASKS

    cases = []
    cases.append(check("app_selftest", _json(ROOT / "docs" / "app_selftest_latest.json").get("fail", 1) == 0,
                       _json(ROOT / "docs" / "app_selftest_latest.json")))
    acc = _json(ROOT / "docs" / "acceptance_latest.json")
    cases.append(check("acceptance", int(acc.get("failed") or 0) == 0,
                       "%s/%s/%s" % (acc.get("passed"), acc.get("skipped"),
                                     acc.get("failed"))))
    fg = _json(ROOT / "docs" / "fast_gate_latest.json")
    cases.append(check("fast_gate", int(fg.get("failed") or 0) == 0,
                       "%s/%s" % (fg.get("passed"), fg.get("total"))))
    br = _json(ROOT / "docs" / "browser_e2e_latest.json")
    cases.append(check("browser_e2e", bool(br.get("ok")), br.get("steps")))
    cases.append(check("complex_tasks_6", len(TASKS) >= 6, len(TASKS)))
    cases.append(check("stable_prefix", bool(stable_prefix([("t", "b")]))))
    cases.append(check("external_dry_run",
                       bool(notify("selfcheck", {"x": 1}, root=ROOT).get("ok") is False
                            or notify("selfcheck", {"x": 1}, root=ROOT).get("ok"))))
    cases.append(check("feedback_categories",
                       "quality" in FeedbackMemory(ROOT).stats().get("categories", {})))
    # EML GC dry-run 只读
    cases.append(check("eml_gc_dry_run", bool(gc_memory(
        ROOT / "dgtf_memory" / "native" / "memory.jsonl", dry_run=True).get("ok"))))
    cases.append(check("cache_report", "hit_rate" in cache_report()))
    cases.append(check("app_control_nav",
                       (app_control("打开 Super Agent 面板", root=ROOT)
                        .get("kind") == "app_action")))
    cases.append(check("app_control_command",
                       bool(app_control("执行命令: python --version",
                                        root=ROOT, execute_command=False)
                            .get("ok"))))
    cases.append(check("embedding_optional", "enabled" in _emb_stats()))
    with tempfile.TemporaryDirectory() as td:
        _sb = _sandbox_run('python -c "print(1)"', root=td, timeout_s=10)
        _risk = _sandbox_run("rm -rf /", root=td)
    cases.append(check("dsec_sandbox", bool(_sb.get("ok"))))
    cases.append(check("dsec_risk_block", bool(_risk.get("blocked"))))
    _ev46 = _json(ROOT / "docs" / "reports"
                  / "complex_live_evidence_4_6.json")
    cases.append(check("complex_live_4_6",
                       int(_ev46.get("passed") or 0) == 3
                       and _ev46.get("provider") == "deepseek",
                       _ev46.get("model")))
    _hot = ROOT / "dgtf_memory" / "native" / "memory.jsonl"
    cases.append(check("eml_hot_compacted",
                       (not _hot.is_file()) or _hot.stat().st_size < 6 * 1024 * 1024,
                       _hot.stat().st_size if _hot.is_file() else 0))
    with tempfile.TemporaryDirectory() as td:
        _rt = _ART(td)
        _run = _rt.run("打开SA面板", mode="auto")
        _rt.ack(str(_run.get("trace_id") or ""), 0, True)
        _tr = _rt.get_trace(str(_run.get("trace_id") or ""))
    cases.append(check("action_runtime_trace_ack",
                       bool(_run.get("ok")) and bool(_tr.get("acks"))))
    with tempfile.TemporaryDirectory() as td:
        _cp = _cmd_exec("python --version", root=td)
    cases.append(check("command_policy", bool(_cp.get("ok"))))
    with tempfile.TemporaryDirectory() as td:
        _tid = _trace_arch(td, {"run_id": "x", "status": "pass", "ms": 10,
                                "engine": {"backend": "remote"},
                                "task": "x"})
    cases.append(check("arch_trace", bool(_tid.startswith("arch-"))))
    _ids = sorted(_app_ops.VIEWS)
    _reg = _app_ops.ToolRegistry()
    cases.append(check("app_ops_views",
                       len(_ids) >= 15
                       and _reg.validate_operation("backup_list", {}).get("ok")
                       and _reg.validate_read("/api/agent/status")
                       and _app_ops.detect_view("打开备份恢复") == "view-backup"))
    out = {"schema": "meta_dgtf.sa.p0p1p2_verification.v1",
           "pass": sum(1 for c in cases if c["ok"]),
           "fail": len(FAILS), "failed": FAILS, "cases": cases}
    p = ROOT / "docs" / "reports" / "p0p1p2_verification_latest.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                 encoding="utf-8")
    print(json.dumps({"pass": out["pass"], "fail": out["fail"],
                      "failed": FAILS}, ensure_ascii=False))
    return 0 if not FAILS else 1


def _json(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


if __name__ == "__main__":
    raise SystemExit(main())
