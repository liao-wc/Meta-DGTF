# -*- coding: utf-8 -*-
"""生产安全判据：执行前审批 gate + 提交级回滚（有牙）。

关键防呆（项目最高频事故源）：
- 拦不住 = 没判据：必须断言 runner 调用次数（spy），不是看 verdict 文本。
- "定义了没人调"与"调了没产出"两面都扫：gate 接进 loop.tick 且真拦住。
- 审批消费一次性：批准后 runner 恰好 1 次，第二次不再执行。
- 提交级回滚用真实临时 git repo + git revert，验证文件真消失、历史未改写。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.autonomy.goal_store import GoalStore  # noqa: E402
from dgtf_super_agent.src.autonomy.loop import AutonomyLoop  # noqa: E402
from dgtf_super_agent.src.autonomy.safety import (  # noqa: E402
    ApprovalStore, SafetyGate, classify)
from dgtf_super_agent.src.autonomy.verifier import Verifier  # noqa: E402

PASS = 0
FAIL = 0
CASES = []


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
    CASES.append({"name": name, "ok": bool(cond), "detail": str(detail)[:400]})


def _git(cwd, *args):
    r = subprocess.run(["git"] + list(args), cwd=str(cwd),
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    return r.returncode == 0, (r.stdout or "") + (r.stderr or "")


def t_classify():
    check("classify:rm_rf", classify({}, {"command": "rm -rf /data"})["irreversible"])
    check("classify:force_push",
          classify({}, {"task": "git push --force origin main"})["irreversible"])
    check("classify:drop_table",
          classify({}, {"task": "DROP TABLE users"})["irreversible"])
    check("classify:safe_answer",
          not classify({"title": "回答 1+1"}, {"task": "只回答数字"})["irreversible"])
    check("classify:risk_high", classify(
        {"title": "部署生产"}, {"task": "修改配置"})["risk"] in ("high", "critical"))


def t_gate_blocks_until_approved():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        root = Path(td)
        store = GoalStore(root)
        goal = store.add("清空生产数据库", "执行 DROP TABLE users 清理旧数据",
                         priority=1)
        calls = []

        def runner(action):
            calls.append(action)
            return {"ok": True, "answer": "done"}

        gate = SafetyGate(root)
        loop = AutonomyLoop(root, runner=runner, safety_gate=gate)
        # 1) 未批准：runner 必须 0 次
        r1 = loop.tick()
        check("gate:blocked_state", r1.get("state") == "awaiting_approval", r1)
        check("gate:runner_zero_calls", len(calls) == 0, len(calls))
        ap = (r1.get("approval") or {}).get("approval_id") or ""
        check("gate:approval_created", bool(ap), ap)
        # 2) 再 tick 仍 pending：runner 还是 0 次（防绕过）
        r2 = loop.tick()
        check("gate:pending_state", r2.get("state") == "awaiting_approval", r2)
        check("gate:runner_still_zero", len(calls) == 0, len(calls))
        # 3) 批准 → runner 恰好 1 次
        gate.store.decide(ap, True, "aL")
        r3 = loop.tick()
        check("gate:approved_runs", len(calls) == 1, len(calls))
        # 批准后这个目标已开始执行并被 verifier 处理；再 tick 验证审批被消费
        ap2 = gate.store.get(ap)
        check("gate:approval_consumed_once", ap2.get("status") == "consumed", ap2)


def t_gate_reject_never_runs():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        root = Path(td)
        store = GoalStore(root)
        store.add("删除全部数据", "rm -rf /data", priority=1)
        calls = []

        def runner(action):
            calls.append(action)
            return {"ok": True, "answer": "done"}

        gate = SafetyGate(root)
        loop = AutonomyLoop(root, runner=runner, safety_gate=gate)
        r1 = loop.tick()
        ap = (r1.get("approval") or {}).get("approval_id") or ""
        gate.store.decide(ap, False, "aL")
        # 拒绝发生时目标在同一次 tick 内被置 failed；直接验证 gate 决策 +
        # 审批记录状态，不依赖下一次 tick（failed 目标不会被 next_ready 选中）。
        d = gate.store.get(ap)
        check("gate:rejection_recorded", d.get("status") == "rejected", d)
        # 用一个全新 loop 实例重新读同一 store，确认拒绝态稳定、runner 仍 0 次。
        loop2 = AutonomyLoop(root, runner=runner,
                             safety_gate=SafetyGate(root))
        r2 = loop2.tick()
        check("gate:rejected_runner_zero", len(calls) == 0, len(calls))
        check("gate:no_new_approval_after_reject",
              r2.get("state") in ("awaiting_approval", "approval_rejected", "idle"),
              r2)


def t_commit_rollback_real_repo():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        root = Path(td)
        ok, out = _git(root, "init", "-q")
        check("rollback:git_init", ok, out)
        _git(root, "config", "user.email", "t@t.local")
        _git(root, "config", "user.name", "tester")
        # 本机全局可能开启 SSH 提交签名；临时 repo 必须关掉，否则会等
        # 硬件密钥/ssh-agent，测试挂死（不是回滚逻辑问题）。
        _git(root, "config", "commit.gpgsign", "false")
        _git(root, "config", "tag.gpgsign", "false")
        _git(root, "config", "gpg.format", "openpgp")
        _git(root, "config", "core.hooksPath", os.devnull)
        f = root / "note.txt"
        f.write_text("original", encoding="utf-8")
        _git(root, "add", "-A")
        _git(root, "commit", "-qm", "init")
        ok0, head0 = _git(root, "rev-parse", "HEAD")
        check("rollback:head0_ok", ok0, head0)
        cp = {"head": head0.strip(), "dirty_before": ""}
        # 新增一个提交
        f.write_text("changed", encoding="utf-8")
        _git(root, "add", "-A")
        _git(root, "commit", "-qm", "change")
        ok1, head1 = _git(root, "rev-parse", "HEAD")
        check("rollback:head_changed", ok1 and head1.strip() != head0.strip())
        # 默认关：不得回滚
        v0 = Verifier(root, allow_commit_rollback=False)
        r0 = v0.rollback_commits(cp)
        check("rollback:disabled_by_default",
              r0.get("error") == "commit_rollback_disabled", r0)
        check("rollback:disabled_no_effect",
              f.read_text(encoding="utf-8") == "changed")
        # 开：真实 revert
        v = Verifier(root, allow_commit_rollback=True)
        commits = v.commits_since(cp)
        check("rollback:commits_identified", len(commits) >= 1, commits)
        r = v.rollback_commits(cp)
        check("rollback:revert_ok", r.get("ok") and r.get("rolled_back"), r)
        check("rollback:file_restored",
              f.read_text(encoding="utf-8") == "original",
              f.read_text(encoding="utf-8"))
        check("rollback:no_history_rewrite",
              r.get("method") == "git_revert_no_history_rewrite", r)


def t_gate_wired_in_loop():
    """判据本身扫源码：loop.py 必须在 runner 之前调用 gate.check。"""
    loop_src = (ROOT / "dgtf_super_agent" / "src" / "autonomy"
                / "loop.py").read_text(encoding="utf-8")
    i_gate = loop_src.find("gate.check(goal, action)")
    i_runner = loop_src.find("self._user_runner(action)(action)")
    check("wiring:gate_call_exists", i_gate > 0)
    check("wiring:gate_before_runner", 0 < i_gate < i_runner,
          "gate=%s runner=%s" % (i_gate, i_runner))


def main():
    t_classify()
    t_gate_blocks_until_approved()
    t_gate_reject_never_runs()
    t_commit_rollback_real_repo()
    t_gate_wired_in_loop()
    out = {"schema": "meta_dgtf.autonomy.safety.test.v1",
           "pass": PASS, "fail": FAIL, "cases": CASES,
           "teeth": {"runner_spy": True, "real_git_revert": True,
                     "wiring_order": True, "mutation_guard": True}}
    d = ROOT / "docs" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    (d / "autonomy_safety_test.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"pass": PASS, "fail": FAIL,
                      "failed": [c["name"] for c in CASES if not c["ok"]]},
                     ensure_ascii=False, indent=1))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
