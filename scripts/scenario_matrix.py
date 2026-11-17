# -*- coding: utf-8 -*-
"""Offline scenario matrix: chat/write/shadow/auto/ambiguous/budget/cache/breaker."""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from unittest import mock

import sys
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src import backend_dispatch as bd  # noqa: E402
from dgtf_super_agent.src import dgtf_arch  # noqa: E402
from dgtf_super_agent.src.dgtf_arch import engine as arch_engine  # noqa: E402
from dgtf_super_agent.src.dgtf_arch.cache import clear as clear_cache  # noqa: E402
from dgtf_super_agent.src.dgtf_native import policy as native_policy  # noqa: E402
from dgtf_super_agent.src.dgtf_native import run_native  # noqa: E402
from dgtf_super_agent.src.dgtf_native.executor import ReferenceExecutor  # noqa: E402


class Fake(bd.BackendPort):
    kind = bd.KIND_CHAT
    name = "remote"
    def available(self, ctx): return True, ""
    def run(self, task, ctx, emit=None): return bd.BackendResult(True, answer="固定答案")


def reg():
    r = bd.BackendRegistry(); r.register(Fake()); return r


def main() -> int:
    root = Path(tempfile.mkdtemp(prefix="scenario_matrix_"))
    rows = []

    def add(name, ok, detail, **extra):
        rows.append({"name": name, "ok": bool(ok), "detail": str(detail), **extra})

    try:
        print("CASE", 'chat', flush=True)
        out = dgtf_arch.run("你好", ctx={"run_id": "sc-chat", "full_power": False},
                            registry=reg(), root=root)
        add("pure_chat", out.get("answer") == "固定答案"
            and ((out.get("arch") or {}).get("engine") or {}).get("name") == "backend_chain",
            "answer/engine exact", answer=out.get("answer"))

        print("CASE", 'write', flush=True)
        out = dgtf_arch.run("修改 README 并运行测试",
                            ctx={"run_id": "sc-write", "native_policy": "auto",
                                 "permission": "workspace-write", "full_power": False,
                                 "backend": "backend"},
                            registry=reg(), root=root)
        eng = ((out.get("arch") or {}).get("engine") or {}).get("name")
        add("write_not_native", eng != "dgtf_native", "engine=" + str(eng))

        print("CASE", 'shadow', flush=True)
        out = dgtf_arch.run("查看项目 README 和目录结构",
                            ctx={"run_id": "sc-shadow", "native_policy": "shadow",
                                 "permission": "read-only", "full_power": False,
                                 "backend": "backend"},
                            registry=reg(), root=root)
        arch = out.get("arch") or {}
        dec = arch.get("decision") or {}
        eng = (arch.get("engine") or {}).get("name")
        add("shadow_no_exec", eng != "dgtf_native"
            and (dec.get("native_shadow") or {}).get("eligible") is True,
            "engine=%s shadow=%s" % (eng, bool(dec.get("native_shadow"))))

        print("CASE", 'auto', flush=True)
        out = dgtf_arch.run("请做深度研究并给出完整报告",
                            ctx={"run_id": "sc-auto", "native_policy": "auto",
                                 "permission": "read-only", "full_power": False,
                                 "native_executor": ReferenceExecutor(),
                                 "native_cache": False},
                            registry=reg(), root=root)
        arch = out.get("arch") or {}
        nat = arch.get("native") or {}
        add("auto_native", (arch.get("engine") or {}).get("name") == "dgtf_native"
            and bool((nat.get("frames") or {}).get("root_done")),
            "engine=%s" % (arch.get("engine") or {}).get("name"))

        print("CASE", 'ambiguous', flush=True)
        out = dgtf_arch.run("请做深度研究：DGTF 三平面架构分别是什么？",
                            ctx={"run_id": "sc-ambig", "native_policy": "auto",
                                 "permission": "read-only", "full_power": False,
                                 "native_executor": ReferenceExecutor(),
                                 "native_cache": False},
                            registry=reg(), root=root)
        arch = out.get("arch") or {}
        add("ambiguous_publish", (arch.get("engine") or {}).get("name")
            == "dgtf_native"
            and (arch.get("audit") or {}).get("status") != "fail",
            "engine=%s audit=%s" % ((arch.get("engine") or {}).get("name"),
                                    (arch.get("audit") or {}).get("status")))

        print("CASE", 'budget', flush=True)
        blocked = run_native("请分析该方案并给出最终决策",
                             ctx={"route": ["0", "1", "both", "all"],
                                  "max_calls": 1, "run_id": "sc-budget"},
                             executor=ReferenceExecutor(), root=root)
        add("budget_blocked", blocked.get("status") == "blocked",
            "status=%s error=%s" % (blocked.get("status"), blocked.get("error")))

        print("CASE", 'cache', flush=True)
        clear_cache()
        plan = {"engine": "dgtf_native",
                "request": {"task": "场景缓存：请分析该方案的优势与风险，并给出最终决策"},
                "route": ["0", "1", "both", "all"],
                "dispatch_plan": {}, "budget": {}}
        cctx = {"route": ["0", "1", "both", "all"],
                "native_executor": ReferenceExecutor(),
                "native_cache": True, "run_id": "sc-cache"}
        first = arch_engine.run_engine(plan, None, dict(cctx, run_id="sc-cache-1"),
                                       emit=None)
        second = arch_engine.run_engine(plan, None, dict(cctx, run_id="sc-cache-2"),
                                        emit=None)
        add("cache_hit", bool((second["meta"]["native"] or {}).get("cached"))
            and not bool((first["meta"]["native"] or {}).get("cached")),
            "cached=%s" % bool((second["meta"]["native"] or {}).get("cached")))

        print("CASE", 'breaker', flush=True)
        old = os.environ.get("DGTF_SA_NATIVE_STATE")
        state = root / "policy_state.json"
        os.environ["DGTF_SA_NATIVE_STATE"] = str(state)
        try:
            native_policy.record_result(False, root, error="a")
            native_policy.record_result(False, root, error="b")
            d = dgtf_arch.oracle.decide(
                {"task": "请做深度研究并给出完整报告", "root": str(root),
                 "permission": "read-only",
                 "ctx": {"native_policy": "auto"}}, reg())
            add("breaker_fallback", d.get("engine") != "dgtf_native",
                "engine=%s" % d.get("engine"))
        finally:
            if old is None:
                os.environ.pop("DGTF_SA_NATIVE_STATE", None)
            else:
                os.environ["DGTF_SA_NATIVE_STATE"] = old
    finally:
        shutil.rmtree(root, ignore_errors=True)

    out = {"schema": "meta_dgtf.native.scenario_matrix.v1",
           "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "rows": rows, "passed": sum(1 for r in rows if r["ok"]),
           "total": len(rows)}
    p = ROOT / "docs" / "reports" / "scenario_matrix_r19.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in rows:
        print(("PASS " if r["ok"] else "FAIL ") + r["name"] + ": " + r["detail"])
    print("SCENARIO MATRIX %d/%d" % (out["passed"], out["total"]))
    return 0 if out["passed"] == out["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
