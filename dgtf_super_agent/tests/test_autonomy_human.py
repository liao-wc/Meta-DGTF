# -*- coding: utf-8 -*-
"""人类协作判据：主动问人→挂起→答复→恢复（有牙）。

防呆：
- 挂起必须真的停：runner spy = 0 次，不是只看 state 文本。
- 答复必须真的被消费：新 loop 实例（模拟独立进程重读磁盘）跑起来后
  runner=1 次且 task 含答复内容。
- emit 必须真发出 question_requested + awaiting_human（消费者由④接线）。
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa.autonomy.goal_store import GoalStore  # noqa: E402
from dgtf_engine.sa.autonomy.human_channel import (  # noqa: E402
    HumanChannel, needs_human)
from dgtf_engine.sa.autonomy.loop import AutonomyLoop  # noqa: E402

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


def t_needs_human():
    check("needs:title", needs_human({"title": "请示是否部署生产"}))
    check("needs:flag", needs_human({"title": "需要确认", "needs_human": True}))
    check("needs:negative", not needs_human({"title": "回答 1+1"}))


def t_ask_answer_persist():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        hc = HumanChannel(root)
        q = hc.ask("是否删除旧备份？", context="磁盘紧张", goal_id="g1")
        check("channel:qid", bool(q.get("qid")), q)
        check("channel:pending_status",
              hc.status(q["qid"])["verdict"] == "pending")
        check("channel:pending_list", len(hc.pending()) == 1)
        # 新实例重读磁盘（模拟独立进程）
        hc2 = HumanChannel(root)
        ans = hc2.answer(q["qid"], "不要删除", "aL")
        check("channel:answered", ans.get("status") == "answered", ans)
        check("channel:answer_read_cross_process",
              hc2.status(q["qid"])["verdict"] == "answered")
        check("channel:answered_for_goal",
              hc2.answered_for_goal("g1").get("answer") == "不要删除")


def t_loop_ask_then_resume():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        store = GoalStore(root)
        store.add("请示采用哪种方案", "询问人决定用 A 还是 B 方案",
                  priority=1, source="test")
        calls = []
        emits = []

        def runner(action):
            calls.append(action)
            return {"ok": True, "answer": "done"}

        hc = HumanChannel(root)
        loop = AutonomyLoop(root, runner=runner, human_channel=hc,
                            emit=lambda e: emits.append(e))
        # 1) 未答：必须挂起，runner 0 次
        r1 = loop.tick()
        check("loop:awaiting_human", r1.get("state") == "awaiting_human", r1)
        check("loop:runner_zero_before_answer", len(calls) == 0, len(calls))
        q = r1.get("question") or {}
        check("loop:question_persisted", bool(q.get("qid")), q)
        check("loop:emit_question_requested",
              any(e.get("state") == "question_requested" for e in emits), emits)
        check("loop:emit_awaiting",
              any(e.get("state") == "awaiting_human" for e in emits), emits)
        # 2) 答复（跨实例）
        HumanChannel(root).answer(q["qid"], "采用 B 方案", "aL")
        # 3) 新 loop 实例恢复
        loop2 = AutonomyLoop(root, runner=runner, human_channel=HumanChannel(root))
        r2 = loop2.tick()
        check("loop:runner_runs_after_answer", len(calls) == 1, len(calls))
        check("loop:answer_injected_into_task",
              "采用 B 方案" in str(calls[0].get("task") or ""),
              calls[0].get("task") if calls else "no call")


def t_wiring():
    src = (ROOT / "dgtf_super_agent" / "src" / "autonomy"
           / "loop.py").read_text(encoding="utf-8")
    i_human = src.find("needs_human(goal)")
    i_gate = src.find("gate.check(goal, action)")
    i_runner = src.find("self._user_runner(action)(action)")
    check("wiring:human_gate_exists", i_human > 0)
    check("wiring:human_before_safety", 0 < i_human < i_gate,
          "h=%s g=%s" % (i_human, i_gate))
    check("wiring:human_before_runner", 0 < i_human < i_runner,
          "h=%s r=%s" % (i_human, i_runner))


def main():
    t_needs_human()
    t_ask_answer_persist()
    t_loop_ask_then_resume()
    t_wiring()
    out = {"schema": "meta_dgtf.autonomy.human.test.v1",
           "pass": PASS, "fail": FAIL, "cases": CASES,
           "teeth": {"runner_spy": True, "cross_process_reload": True,
                     "emit_events": 2, "wiring_order": True}}
    d = ROOT / "docs" / "reports"
    d.mkdir(parents=True, exist_ok=True)
    (d / "autonomy_human_test.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"pass": PASS, "fail": FAIL,
                      "failed": [c["name"] for c in CASES if not c["ok"]]},
                     ensure_ascii=False, indent=1))
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
