# -*- coding: utf-8 -*-
"""构造性调度器场景（guard 学习 / enforce-loss 判据共用）。

背景
----
V2.4.1 起 auto_reentry / early_solve 使 ascend 下 both/all 仍会实跑；离线扫描
1262 份真实产物，没有任何包满足「planned skip + 对应层 views 齐全」，
导致 guard_replay / guard_survey / enforce_loss 三个判据无夹具可用（历史包已清理）。

做法
----
用 LayerScheduler 本身构造该场景（不是手改产物）：
- shadow 模式（enforce=False）+ allow_relaxed=True + qtype=fact；
- 在 both/all 前临时清空上游信号并把 tension_seen/decision_goal 置 False
  使 _skip_reason 真实返回 relaxed skip（trace 里是 skip，但 shadow 不真跳）；
- 把真实 views 喂给 after_layer / finalize，guard 学到「该层上次跳过了信号」；
- 复跑同一场景不再 skip。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))

ROUTE = ["0", "1", "both", "all"]


def constructed_guard_run(pack: dict, qtype: str = "fact") -> dict:
    """返回 planned_skips / learned / after_skips / guard / trace_before。"""
    from dgtf_v2.layer_state_machine import LayerScheduler

    views = pack.get("views") or {}

    def once(guard: dict):
        # 题面不能含「张力/冲突/矛盾/对立/二选一/是否必须」（会触发 _tension_hint）
        sch = LayerScheduler("构造场景示例问题", ROUTE, enforce=False,
                             qtype=qtype, guard=guard, allow_relaxed=True,
                             guard_path=None)
        sch.goal = {"end": "1"}
        results = {}
        for e in ROUTE:
            hold = dict(results)
            if e in ("both", "all"):
                results.clear()
                sch.state["tension_seen"] = False
                sch.state["decision_goal"] = False
            sch.before_layer(e, results)
            results.update(hold)
            if isinstance(views.get(e), dict):
                results[e] = views[e]
                sch.after_layer(e, views[e])
        planned = [t["layer"] for t in sch.trace if t.get("action") == "skip"]
        learned = sch.finalize(views)
        return planned, learned, dict(sch.guard), list(sch.trace)

    guard: dict = {}
    before, learned, guard, tr = once(guard)
    after, _learned2, guard2, _tr2 = once(guard)
    return {"planned_skips": before, "learned": learned,
            "after_skips": after, "guard": guard2, "trace_before": tr}
