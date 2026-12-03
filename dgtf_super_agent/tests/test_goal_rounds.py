# -*- coding: utf-8 -*-
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from dgtf_super_agent.src import goal_rounds as gr

class TestGoalRounds(unittest.TestCase):
    def test_new_and_can_continue(self):
        s = gr.new("完成迁移", max_rounds=3, now=100)
        self.assertEqual(s["phase"], "active")
        self.assertEqual(s["activation"], "armed")
        self.assertEqual(gr.remaining(s), 3)
        self.assertTrue(gr.can_continue(s))

    def test_record_round_reaches_limit(self):
        s = gr.new("完成迁移", max_rounds=2, now=100)
        s = gr.update(s, "record_round", now=101)
        self.assertEqual(s["rounds_started"], 1)
        self.assertTrue(gr.can_continue(s))
        s = gr.update(s, "record_round", now=102)
        self.assertEqual(s["rounds_started"], 2)
        self.assertEqual(s["phase"], "blocked")
        self.assertEqual(s["blocker"]["code"], "round-limit")
        self.assertFalse(gr.can_continue(s))
        with self.assertRaises(ValueError):
            gr.update(s, "record_round")

    def test_pause_resume_and_blocker(self):
        s = gr.new("目标", max_rounds=5, now=1)
        s = gr.update(s, "pause", now=2)
        self.assertEqual(s["phase"], "paused")
        self.assertFalse(gr.can_continue(s))
        s = gr.update(s, "block", {"code": "budget", "message": "无额度"}, now=3)
        self.assertEqual(s["phase"], "blocked")
        s = gr.update(s, "resume", now=4)
        self.assertEqual(s["phase"], "active")
        self.assertEqual(s["activation"], "armed")
        self.assertEqual(s["blocker"], {})
        self.assertTrue(gr.can_continue(s))

    def test_session_boundary_disarms_active(self):
        s = gr.new("目标", max_rounds=5, now=1)
        s2 = gr.on_session_boundary(s, now=2)
        self.assertEqual(s2["phase"], "active")
        self.assertEqual(s2["activation"], "disarmed")
        self.assertFalse(gr.can_continue(s2))
        self.assertGreater(s2["revision"], s["revision"])

    def test_edit_and_stale_revision(self):
        s = gr.new("旧目标", max_rounds=5, now=1)
        old = s["revision"]
        s2 = gr.update(s, "edit", {"goal": "新目标", "max_goal_rounds": 9},
                       expected_revision=old, now=2)
        self.assertEqual(s2["goal"], "新目标")
        self.assertEqual(s2["max_goal_rounds"], 9)
        with self.assertRaises(ValueError):
            gr.update(s2, "edit", {"goal": "x"}, expected_revision=old)

    def test_complete_stops_continuation(self):
        s = gr.new("目标", now=1)
        s = gr.update(s, "complete", now=2)
        self.assertEqual(s["phase"], "complete")
        self.assertFalse(gr.can_continue(s))
        with self.assertRaises(ValueError):
            gr.update(s, "resume")
        with self.assertRaises(ValueError):
            gr.update(s, "pause")

    def test_summary(self):
        s = gr.new("目标", max_rounds=4, now=1)
        s = gr.update(s, "record_round", now=2)
        out = gr.summary(s)
        self.assertEqual(out["rounds_started"], 1)
        self.assertEqual(out["remaining"], 3)
        self.assertEqual(out["activation"], "armed")
        self.assertEqual(out["phase"], "active")

    def test_driver_blocks_when_round_limit_reached(self):
        from dgtf_super_agent.src import autonomy_driver as drv
        from dgtf_super_agent.src import autonomy_loop as loop
        st = loop.new_state("轮次测试", max_steps=5)
        st["status"] = loop.STATUS_RUNNING
        st["goal_rounds"] = gr.new("轮次测试", max_rounds=1, now=1)
        st["goal_rounds"]["rounds_started"] = 1
        called = []
        out = drv._tick_one(st, lambda s: called.append(1) or {"ok": True},
                            lambda: True, now=2.0)
        self.assertEqual(out["status"], loop.STATUS_BLOCKED)
        self.assertEqual(out["stop_reason"], "round_limit")
        self.assertEqual(called, [])

    def test_driver_records_round_and_completes(self):
        from dgtf_super_agent.src import autonomy_driver as drv
        from dgtf_super_agent.src import autonomy_loop as loop
        st = loop.new_state("轮次测试", max_steps=2)
        st["status"] = loop.STATUS_RUNNING
        st["goal_rounds"] = gr.new("轮次测试", max_rounds=4, now=1)
        out = drv._tick_one(st, lambda s: {"ok": True, "progress": True},
                            lambda: True, now=2.0)
        self.assertEqual(out["goal_rounds"]["rounds_started"], 1)
        self.assertEqual(out["status"], loop.STATUS_RUNNING)
        out2 = drv._tick_one(out, lambda s: {"ok": True, "progress": True},
                             lambda: True, now=3.0)
        self.assertEqual(out2["status"], loop.STATUS_DONE)
        self.assertEqual(out2["goal_rounds"]["phase"], "complete")

    def test_driver_disarms_goals_restored_from_previous_process(self):
        from dgtf_super_agent.src import autonomy_driver as drv
        from dgtf_super_agent.src import autonomy_loop as loop
        with tempfile.TemporaryDirectory() as td:
            store_path = Path(td) / "missions.json"
            old = loop.new_state("旧目标", max_steps=5)
            old["mission_id"] = "old"
            old["status"] = loop.STATUS_RUNNING
            old["goal_rounds"] = gr.new("旧目标", max_rounds=5, now=1)
            new = loop.new_state("新目标", max_steps=5)
            new["mission_id"] = "new"
            new["status"] = loop.STATUS_RUNNING
            new["goal_rounds"] = gr.new("新目标", max_rounds=5, now=time.time() + 10)
            store_path.write_text(json.dumps({
                "missions": {"old": old, "new": new},
                "order": ["old", "new"]}, ensure_ascii=False), encoding="utf-8")
            with patch.object(drv, "STORE_PATH", store_path), \
                    patch.object(drv, "LEGACY_PATH", Path(td) / "none.json"), \
                    patch.dict(drv._BOUNDARY, {"done": False}):
                drv._BOUNDARY_AT = time.time()
                st = drv.load_state("old")
                self.assertEqual(st["status"], loop.STATUS_PAUSED)
                self.assertEqual(st["goal_rounds"]["activation"], "disarmed")
                self.assertGreater(st["goal_rounds"]["revision"], 1)
                fresh = json.loads(store_path.read_text(encoding="utf-8"))
                self.assertEqual(fresh["missions"]["new"]["goal_rounds"]["activation"],
                                 "armed")

    def test_driver_edit_goal_with_cas(self):
        from dgtf_super_agent.src import autonomy_driver as drv
        from dgtf_super_agent.src import autonomy_loop as loop
        with tempfile.TemporaryDirectory() as td:
            store_path = Path(td) / "missions.json"
            st = loop.new_state("旧目标", max_steps=5)
            st["mission_id"] = "m-edit"
            st["status"] = loop.STATUS_PAUSED
            st["goal_rounds"] = gr.new("旧目标", max_rounds=3, now=1)
            store_path.write_text(json.dumps({"missions": {"m-edit": st},
                                              "order": ["m-edit"]}),
                                  encoding="utf-8")
            with patch.object(drv, "STORE_PATH", store_path), \
                    patch.object(drv, "LEGACY_PATH", Path(td) / "none.json"), \
                    patch.dict(drv._BOUNDARY, {"done": True}):
                out = drv.edit_goal("m-edit", "新目标", 5,
                                    expected_revision=1)
                self.assertTrue(out.get("ok"))
                self.assertEqual(out["state"]["goal"], "新目标")
                self.assertEqual(out["state"]["goal_rounds"]["max_goal_rounds"], 5)
                stale = drv.edit_goal("m-edit", "x", 9, expected_revision=1)
                self.assertFalse(stale.get("ok"))
                self.assertIn("stale", str(stale.get("error") or ""))

    def test_approve_plan_starts_execution_with_plan(self):
        from dgtf_super_agent.src import autonomy_driver as drv
        from dgtf_super_agent.src import autonomy_loop as loop
        with tempfile.TemporaryDirectory() as td:
            store_path = Path(td) / "missions.json"
            st = loop.new_state("写一个文件", max_steps=4)
            st["mission_id"] = "m-plan"
            st["status"] = loop.STATUS_DONE
            st["plan_only"] = True
            st["last_output"] = "1. 读取\n2. 写入\n3. 验证"
            st["goal_rounds"] = gr.new("写一个文件", max_rounds=3, now=1)
            store_path.write_text(json.dumps({"missions": {"m-plan": st},
                                              "order": ["m-plan"]}),
                                  encoding="utf-8")
            calls = []
            def _fake_start(*args, **kwargs):
                calls.append((args, kwargs))
                return {"ok": True, "fake": True}
            with patch.object(drv, "STORE_PATH", store_path), \
                    patch.object(drv, "LEGACY_PATH", Path(td) / "none.json"), \
                    patch.dict(drv._BOUNDARY, {"done": True}), \
                    patch.object(drv, "start", _fake_start):
                out = drv.approve_plan("m-plan", allow_write=False, max_steps=2)
                self.assertTrue(out.get("ok"))
                self.assertEqual(len(calls), 1)
                _args, kw = calls[0]
                self.assertEqual(_args[0], "写一个文件")
                self.assertFalse(kw.get("plan_only"))
                self.assertEqual(kw.get("permission"), drv.executor_port.READ_ONLY)
                self.assertIn("已批准计划", kw.get("instructions") or "")
                self.assertIn("写入", kw.get("instructions") or "")
                saved = json.loads(store_path.read_text(encoding="utf-8"))
                self.assertEqual(saved["missions"]["m-plan"]["plan_status"], "approved")
                bad = drv.approve_plan("m-plan", allow_write=True)
                self.assertTrue(bad.get("ok"))

    def test_driver_lists_plan_missions(self):
        from dgtf_super_agent.src import autonomy_driver as drv
        from dgtf_super_agent.src import autonomy_loop as loop
        with tempfile.TemporaryDirectory() as td:
            store_path = Path(td) / "missions.json"
            st = loop.new_state("计划A", max_steps=2)
            st["mission_id"] = "m-plan-a"
            st["status"] = loop.STATUS_DONE
            st["plan_only"] = True
            st["plan_status"] = "pending"
            st["last_output"] = "计划正文"
            st["updated_at"] = 10.0
            st["goal_rounds"] = gr.new("计划A", max_rounds=2, now=1)
            store_path.write_text(json.dumps({"missions": {"m-plan-a": st},
                                              "order": ["m-plan-a"]}),
                                  encoding="utf-8")
            with patch.object(drv, "STORE_PATH", store_path), \
                    patch.object(drv, "LEGACY_PATH", Path(td) / "none.json"):
                out = drv.plans()
                self.assertTrue(out.get("ok"))
                self.assertEqual(out["count"], 1)
                self.assertEqual(out["plans"][0]["mission_id"], "m-plan-a")
                self.assertEqual(out["plans"][0]["plan_status"], "pending")
                self.assertIn("计划正文", out["plans"][0]["plan_output"])
                self.assertEqual(out["plans"][0]["goal_rounds"]["max_goal_rounds"], 2)

    def test_driver_reject_plan(self):
        from dgtf_super_agent.src import autonomy_driver as drv
        from dgtf_super_agent.src import autonomy_loop as loop
        with tempfile.TemporaryDirectory() as td:
            store_path = Path(td) / "missions.json"
            st = loop.new_state("计划任务", max_steps=3)
            st["mission_id"] = "m-rej"
            st["status"] = loop.STATUS_DONE
            st["plan_only"] = True
            st["last_output"] = "计划内容"
            st["goal_rounds"] = gr.new("计划任务", max_rounds=2, now=1)
            store_path.write_text(json.dumps({"missions": {"m-rej": st},
                                              "order": ["m-rej"]}),
                                  encoding="utf-8")
            with patch.object(drv, "STORE_PATH", store_path), \
                    patch.object(drv, "LEGACY_PATH", Path(td) / "none.json"), \
                    patch.dict(drv._BOUNDARY, {"done": True}):
                out = drv.reject_plan("m-rej", reason="不采纳")
                self.assertTrue(out.get("ok"))
                self.assertEqual(out["state"]["plan_status"], "rejected")
                saved = json.loads(store_path.read_text(encoding="utf-8"))
                self.assertEqual(saved["missions"]["m-rej"]["plan_status"], "rejected")


if __name__ == "__main__":
    unittest.main()
