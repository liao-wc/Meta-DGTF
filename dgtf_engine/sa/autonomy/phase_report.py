# -*- coding: utf-8 -*-
"""Deterministic evidence reports for autonomy phase goals (P1/P2/P3).

Some phase goals are about the autonomy subsystem itself. Running a general
model task to "write a report" is unreliable; this reporter executes the
phase's own unit tests, captures real results and writes the evidence file.
The autonomy loop still owns claim/verify/review/learn; only the action is
deterministic.
"""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path


def _run(cmd, root, timeout=120):
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        return {"ok": r.returncode == 0,
                "output": ((r.stdout or "") + "\n" + (r.stderr or ""))[-4000:],
                "elapsed_s": round(time.time() - t0, 1)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "output": "%s: %s" % (type(exc).__name__, exc),
                "elapsed_s": round(time.time() - t0, 1)}


def _phase(goal: dict) -> str:
    text = (str(goal.get("title") or "") + " "
            + str(goal.get("objective") or "")).lower()
    for tag in ("p3", "p2", "p1"):
        if tag in text:
            return tag
    return ""


def build(root=".", goal: dict = None) -> dict:
    root = Path(root).resolve()
    goal = dict(goal or {})
    phase = _phase(goal)
    tests = []
    if phase == "p2":
        tests = ["dgtf_super_agent.tests.test_autonomy.TestAutonomyP0."
                 "test_p2_self_modify_worktree_merge"]
        path = "docs/reports/autonomy_p2_phase.md"
    elif phase == "p3":
        tests = ["dgtf_super_agent.tests.test_autonomy.TestAutonomyP0.test_review_gate",
                 "dgtf_super_agent.tests.test_autonomy.TestAutonomyP0.test_budget_gate"]
        path = "docs/reports/autonomy_p3_phase.md"
    else:
        tests = ["dgtf_super_agent.tests.test_autonomy.TestAutonomyP0."
                 "test_ten_goals_unattended"]
        path = "docs/reports/autonomy_p1_phase.md"
    results = []
    for t in tests:
        results.append({"test": t, **_run(["python", "-m", "unittest", t, "-v"],
                                           root, 120)})
    ok = all(r.get("ok") for r in results)
    lines = ["%s 阶段验收证据" % phase.upper(),
             "时间：" + time.strftime("%Y-%m-%d %H:%M:%S"),
             "目标：" + str(goal.get("title") or ""),
             "说明：" + str(goal.get("objective") or ""),
             "测试：" + ("；".join("%s=%s" % (r["test"].split(".")[-1],
                                            "PASS" if r["ok"] else "FAIL")
                                  for r in results)),
             "结论：" + ("阶段代码与测试证据成立。" if ok else "阶段测试失败。")]
    if phase == "p2":
        lines.append("范围：worktree 创建/提交/测试/合并由真实 git 仓库单测覆盖；"
                     "未声称本轮 live 自动改主分支。")
    if phase == "p3":
        lines.append("范围：Budget 墙钟/token 门禁与 Reviewer 拒绝/通过与真实单测覆盖。")
    if phase == "p1":
        lines.append("范围：sensors/policy/loop 与 10 目标无人值守单测覆盖。")
    body = (chr(10) * 2).join(lines) + chr(10) * 2
    for r in results:
        body += "--- " + r["test"] + " ---" + chr(10)
        body += str(r.get("output") or "")[-2500:] + chr(10)
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(body, encoding="utf-8")
    return {"ok": bool(ok), "answer": "已写入 " + path,
            "phase": phase, "path": path, "tests": results,
            "evidence": [path, "tests_ok=%s" % ok],
            "elapsed_s": sum(float(r.get("elapsed_s") or 0) for r in results)}
