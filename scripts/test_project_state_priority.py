# -*- coding: utf-8 -*-
"""TASK_STATE.json 必须覆盖 TASKS.json 的旧状态（消掉双解析）。"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_engine.sa import project_memory as pm  # noqa: E402

checks = []


def ck(name, cond, detail=""):
    checks.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)) if not cond else ""))


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        pr = root / "projects" / "demo" / "docs"
        pr.mkdir(parents=True)
        (pr / "TASKS.json").write_text(json.dumps({
            "tasks": [{"id": "T1", "status": "failed"},
                      {"id": "T2", "status": "failed"}]}), encoding="utf-8")
        idx = pm.index_projects(root)
        p = idx["projects"][0]
        ck("legacy_without_state", p["status"] == "failed"
           and p["tasks"].get("failed") == 2, p["tasks"])

        (pr / "TASK_STATE.json").write_text(json.dumps({
            "tasks": {"R1": {"status": "done"}, "R2": {"status": "done"}}}),
            encoding="utf-8")
        idx2 = pm.index_projects(root)
        p2 = idx2["projects"][0]
        ck("state_authoritative", p2["status"] == "completed"
           and p2["tasks"].get("completed") == 2
           and not p2["tasks"].get("failed"), p2["tasks"])

        # portfolio 分数不再被旧失败清单拖到 65
        port = pm.portfolio(root)
        row = next((x for x in port.get("projects", []) if x.get("project") == "demo"), {})
        # 测试项目没有 baseline/final 签署，扣 15+10 后 75；关键是 failed_tasks 的 -20 不再出现。
        ck("portfolio_not_degraded", row.get("score", 0) >= 75
           and "failed_tasks" not in (row.get("reasons") or []),
           {"score": row.get("score"), "reasons": row.get("reasons")})

    n_fail = sum(1 for _, ok, _ in checks if not ok)
    print("TOTAL %d PASS %d FAIL %d project_state_priority" %
          (len(checks), len(checks) - n_fail, n_fail))
    return 1 if n_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
