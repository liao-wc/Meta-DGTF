# -*- coding: utf-8 -*-
"""Agent 内核 dry-run 评测：只验证调度与报告，不调用 LLM。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from meta_dgtf_agent.runtime import DryRunExecutor
from meta_dgtf_agent.service import AgentService


def main() -> int:
    cases = json.loads((Path(__file__).parent / "cases.json").read_text(encoding="utf-8"))
    out = []
    for c in cases:
        svc = AgentService(DryRunExecutor(), state_dir=Path(".agent_state") / c["id"])
        report = svc.run(c["question"])
        ok = (report.get("status") == c["expect_status"]
              and len(report.get("steps") or []) == int(c["expect_steps"]))
        out.append({"id": c["id"], "ok": bool(ok), "status": report.get("status"),
                    "steps": len(report.get("steps") or [])})
    passed = sum(1 for x in out if x["ok"])
    print(json.dumps({"schema": "meta_dgtf_agent.eval.v1",
                      "n": len(out), "pass": passed,
                      "fail": len(out) - passed, "rows": out},
                     ensure_ascii=False, indent=2))
    return 0 if passed == len(out) else 1


if __name__ == "__main__":
    raise SystemExit(main())
