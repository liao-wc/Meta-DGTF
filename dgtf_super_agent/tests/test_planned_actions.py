# -*- coding: utf-8 -*-
"""规划后端判据：解析健壮性 + 模型建议必须过白名单 + 失败留痕。

用假规划器，零成本、不连网页。
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa import backend_impls as bi
from dgtf_engine.sa.backend_dispatch import BackendResult
from dgtf_engine.sa.planned_actions_backend import (PlannedActionsBackend,
                                                           parse_actions)


class FakePlanner:
    def __init__(self, answer="", ok=True, note=""):
        self.answer, self.ok, self.note = answer, ok, note

    def run(self, task, ctx=None, emit=None):
        return BackendResult(self.ok, answer=self.answer, note=self.note)


def run_with(planner, task, ctx=None):
    reg = bd.BackendRegistry()
    reg.register(PlannedActionsBackend(planner=planner))
    c = {"allow_planning": True}
    c.update(dict(ctx or {}))
    return bd.dispatch(task, c, reg)


class TestPlannedActions(unittest.TestCase):
    def test_parse_actions_forms(self):
        self.assertEqual(parse_actions('[{"op":"mkdir","path":"tmp/a"}]')[0]["op"],
                         "mkdir")
        self.assertEqual(len(parse_actions(
            '好的：\n```json\n[{"op":"mkdir","path":"tmp/a"}]\n```\n以上')), 1)
        self.assertEqual(parse_actions("完全没有数组"), [])
        self.assertEqual(parse_actions('{"op":"mkdir"}'), [])
        self.assertEqual(parse_actions('[1,"x",{"op":"mkdir"}]')[0]["op"], "mkdir")

    def test_plan_and_execute(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        planner = FakePlanner('```json\n[{"op":"mkdir","path":"tmp/p"},'
                              '{"op":"write_file","path":"tmp/p/a.txt",'
                              '"content":"PLAN_OK"}]\n```')
        out = run_with(planner, "写个文件", {"root": tmp.name})
        self.assertTrue(out["ok"], out)
        self.assertEqual(out["backend"], "planned_actions")
        self.assertEqual((Path(tmp.name) / "tmp" / "p" / "a.txt").read_text(
            encoding="utf-8"), "PLAN_OK")

    def test_model_cannot_escape_whitelist(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        planner = FakePlanner('[{"op":"write_file","path":"docs/evil.md",'
                              '"content":"x"}]')
        out = run_with(planner, "写文件", {"root": tmp.name})
        self.assertFalse(out["ok"])
        self.assertIn("白名单", out["attempts"][0]["note"])
        self.assertFalse((Path(tmp.name) / "docs" / "evil.md").exists())

    def test_model_cannot_run_dangerous_command(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        planner = FakePlanner('[{"op":"run_cmd","cmd":"format c:"}]')
        out = run_with(planner, "跑一下", {"root": tmp.name})
        self.assertFalse(out["ok"])
        self.assertIn("白名单", out["attempts"][0]["note"])

    def test_planner_failure_and_empty(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = run_with(FakePlanner(ok=False, note="网页未登录"), "写文件",
                       {"root": tmp.name})
        self.assertFalse(out["ok"])
        self.assertIn("规划失败", out["attempts"][0]["note"])
        out2 = run_with(FakePlanner("我无法完成这个任务"), "写文件",
                        {"root": tmp.name})
        self.assertFalse(out2["ok"])
        self.assertIn("没有产出", out2["attempts"][0]["note"])

    def test_explicit_actions_skip_planner(self):
        b = PlannedActionsBackend(planner=FakePlanner("不该被调用"))
        ok, why = b.available({"allow_planning": True,
                               "actions": [{"op": "mkdir", "path": "tmp/x"}]})
        self.assertFalse(ok)
        self.assertIn("已有显式", why)

    def test_registered_and_chain(self):
        r = bi.build_registry()
        self.assertIn("planned_actions", r.names())
        p = bd.plan("帮我在 tmp 下写个文件", {}, r)
        self.assertNotEqual(p["chosen"], "planned_actions",
                            "默认不能让 40s 必败的后端当首选")
        # 2.11.357 起质量优先：planned_actions(q0) 不会自然抢链首；
        # 显式开启后应由 prefer_backend 把它提到首位（用户明确要用的语义）。
        p_on = bd.plan("帮我在 tmp 下写个文件",
                       {"allow_planning": True,
                        "prefer_backend": "planned_actions"}, r)
        self.assertEqual(p_on["chosen"], "planned_actions",
                         "显式开启 + 首选后规划后端才参与")
        # 2.11.358 起 balanced 质量优先：纯对话首选 remote，而不是网页版。
        # ★ 2026-11-18：remote.available() 新增余额感知（欠费自动剔除），
        #   账户余额是外部可变状态，会让本判据随机红。这里显式跳过余额探测，
        #   让判据回到它真正要锁的事——「规划后端不能抢走纯对话」。
        p2 = bd.plan("今天天气怎么样",
                     {"skip_balance_probe": True, "budget_mode": "balanced"}, r)
        # SA V0.16.0 意图路由：实时问题优先免费网页后端（若可用），
        # 但无论哪种环境都不能被 planning 后端抢走。
        self.assertNotEqual(p2["chosen"], "planned_actions")
        p3 = bd.plan("今天天气怎么样",
                     {"skip_balance_probe": True, "budget_mode": "balanced",
                      "allow_web_fresh": False}, r)
        self.assertEqual(p3["chosen"], "remote",
                         "关闭意图路由时纯对话按质量优先，不能被规划后端抢走")
        self.assertNotEqual(p3["chosen"], "planned_actions")


if __name__ == "__main__":
    unittest.main()
