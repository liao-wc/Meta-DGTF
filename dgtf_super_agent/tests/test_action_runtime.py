# -*- coding: utf-8 -*-
"""行动运行时测试：规则/LLM/兜底/联动/trace。"""
from __future__ import annotations

import json
import tempfile
import unittest
from types import SimpleNamespace

from dgtf_super_agent.src.dgtf_arch.action_runtime import ActionRuntime, trace_arch


class _FakeLLM:
    def __init__(self, calls):
        self.calls = calls.__iter__()

    def chat(self, messages, **kwargs):
        return SimpleNamespace(content="", tool_calls=list(next(self.calls)))


def _call(name, args):
    return SimpleNamespace(function=SimpleNamespace(
        name=name, arguments=json.dumps(args)))


class TestActionRuntime(unittest.TestCase):
    def test_rule_exact_no_llm(self):
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td, llm=None)
            out = rt.run("打开SA面板", mode="auto")
            trace_id = out["trace_id"]
            trace = rt.get_trace(trace_id)
        self.assertTrue(out["ok"])
        self.assertEqual(out["source"], "rule")
        self.assertEqual(out["actions"][0]["target"], "view-agent")
        self.assertEqual(trace["selected"], "rule")

    def test_llm_fuzzy(self):
        with tempfile.TemporaryDirectory() as td:
            llm = _FakeLLM([[_call("open_sheet", {"target": "view-agent"})]])
            rt = ActionRuntime(td, llm=llm)
            out = rt.run("切到那个能看到智能体的页面", mode="auto")
        self.assertTrue(out["ok"])
        self.assertEqual(out["source"], "llm")

    def test_rule_fallback_when_llm_fails(self):
        class Bad:
            def chat(self, *a, **k):
                raise RuntimeError("no api")
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td, llm=Bad())
            out = rt.run("打开SA面板", mode="auto")
        self.assertTrue(out["ok"])
        self.assertEqual(out["source"], "rule")

    def test_linked_two_actions_rule(self):
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td)
            out = rt.run("打开SA面板并刷新", mode="linked")
        self.assertEqual(out["mode"], "linked")
        self.assertGreaterEqual(len(out["actions"]), 2)

    def test_no_candidate_falls_back_chat(self):
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td)
            out = rt.run("解释一下量子力学", mode="auto")
        self.assertFalse(out["ok"])
        self.assertEqual(out["fallback"], "chat")

    def test_command_dry_run(self):
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td)
            out = rt.run("执行命令: python --version", mode="auto")
        self.assertTrue(out["ok"])
        self.assertFalse(out["results"][0].get("executed"))


class TestMoreRuntime(unittest.TestCase):
    def test_arch_trace(self):
        with tempfile.TemporaryDirectory() as td:
            arch = {"run_id": "r1", "task": "x", "status": "pass", "ms": 120,
                    "engine": {"name": "dgtf_native", "backend": "remote",
                               "meta": {"orchestration_plan": {
                                   "mode": "native", "backends": ["remote"]}}},
                    "tools": ["read_file"],
                    "attempts": [{"backend": "remote", "ok": True}]}
            tid = trace_arch(td, arch)
            t = ActionRuntime(td).get_trace(tid)
        self.assertEqual(t.get("mode_selected"), "native")
        self.assertTrue(tid.startswith("arch-"))

    def test_llm_multi_round(self):
        class LLM:
            def __init__(self):
                self.i = 0
            def chat(self, messages, **kw):
                self.i += 1
                if self.i == 1:
                    return SimpleNamespace(content="", tool_calls=[
                        _call("open_sheet", {"target": "view-agent"})])
                return SimpleNamespace(content="", tool_calls=[
                    _call("refresh_all", {})])
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td, llm=LLM())
            out = rt.run("打开SA面板并刷新", mode="linked")
        self.assertTrue(out["ok"])
        names = [a.get("name") for a in out["actions"]]
        self.assertIn("open_sheet", names)

    def test_ack_updates_trace(self):
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td)
            out = rt.run("打开SA面板", mode="auto")
            tid = out["trace_id"]
            rt.ack(tid, 0, True, approved=True)
            t = rt.get_trace(tid)
        self.assertTrue(t.get("acks"))
        self.assertTrue(t["acks"][0].get("ok"))
        self.assertTrue(t["acks"][0].get("approved"))

    def test_preferred_backend_from_stats(self):
        from dgtf_super_agent.src.dgtf_arch.action_runtime import (
            ActionStats, preferred_backend)
        with tempfile.TemporaryDirectory() as td:
            st = ActionStats(td)
            for _ in range(3):
                st.record("backend", "remote", True, 100)
                st.record("backend", "dsh", True, 600)
            pref = preferred_backend(td, min_n=3)
        self.assertEqual(pref, "remote")

    def test_app_view_registry(self):
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td)
            out = rt.run("打开备份恢复", mode="auto")
        self.assertTrue(out["ok"])
        self.assertEqual(out["actions"][0]["target"], "view-backup")

    def test_app_operation_registry(self):
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td)
            out = rt.run("查看备份列表", mode="auto")
        self.assertTrue(out["ok"])
        self.assertEqual(out["actions"][0]["operation"], "backup_list")

    def test_sensitive_operation_not_executed_without_args(self):
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td)
            out = rt.run("创建备份", mode="auto")
        self.assertEqual(out.get("fallback"), "chat")

    def test_high_risk_action_marks_confirm(self):
        from types import SimpleNamespace
        import json as _json
        class LLM:
            def chat(self, messages, **kw):
                return SimpleNamespace(content="", tool_calls=[
                    SimpleNamespace(function=SimpleNamespace(
                        name="app_operation",
                        arguments=_json.dumps({
                            "operation": "backup_restore",
                            "args": {"name": "b.dgtfbak", "password": "p",
                                     "confirm": "RESTORE"}})))])
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td, llm=LLM())
            out = rt.run("恢复备份", mode="llm")
        self.assertTrue(out["ok"])
        self.assertTrue(out["actions"][0].get("confirm"))
        self.assertEqual(out["actions"][0].get("risk"), "critical")

    def test_approval_gate(self):
        from types import SimpleNamespace
        import json as _json
        class LLM:
            def chat(self, messages, **kw):
                return SimpleNamespace(content="", tool_calls=[
                    SimpleNamespace(function=SimpleNamespace(
                        name="app_operation",
                        arguments=_json.dumps({
                            "operation": "app_restart",
                            "args": {"confirm": "RESTART"}})))])
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td, llm=LLM())
            out = rt.run("重启应用", mode="llm")
            tid = out["trace_id"]
            bad = rt.approve(tid, 0, "u", "viewer", True)
            good = rt.approve(tid, 0, "owner", "owner", True, "ok")
            t = rt.get_trace(tid)
        self.assertFalse(bad.get("ok"))
        self.assertTrue(good.get("ok"))
        self.assertTrue(t.get("approvals"))
        self.assertTrue(t["actions"][0].get("approved"))

    def test_list_approvals(self):
        import json as _json, time as _time
        from pathlib import Path as _P
        with tempfile.TemporaryDirectory() as td:
            d = _P(td) / "dgtf_memory" / "action_traces"
            d.mkdir(parents=True)
            tr = {"schema": "dgtf.sa.action_trace.v1", "trace_id": "ap-1",
                  "task": "x", "actions": [{"name": "app_operation",
                  "operation": "app_restart", "risk": "critical",
                  "approved": True}],
                  "approvals": [{"approver": "owner", "role": "owner",
                                 "approved": True}], "mtime": _time.time()}
            (d / "ap-1.json").write_text(_json.dumps(tr), encoding="utf-8")
            rt = ActionRuntime(td)
            rows = rt.list_approvals(10)
            ap = rt.list_approvals(10, 0, "approved")
            rj = rt.list_approvals(10, 0, "rejected")
        self.assertEqual(rows[0]["trace_id"], "ap-1")
        self.assertTrue(rows[0]["approved"])
        self.assertEqual(len(ap), 1)
        self.assertEqual(len(rj), 0)

    def test_route_preference_candidate_chain(self):
        from dgtf_super_agent.src.backend_dispatch import (
            BackendPort, BackendRegistry, KIND_CHAT, COST_PAID)
        from dgtf_super_agent.src.dgtf_arch.action_runtime import (
            ActionStats, route_preference)
        class B(BackendPort):
            def __init__(self, name, quality):
                self.name = name
                self.kind = KIND_CHAT
                self.quality = quality
                self.cost = COST_PAID
        with tempfile.TemporaryDirectory() as td:
            st = ActionStats(td)
            for _ in range(3):
                st.record("backend", "a", True, 100)
                st.record("backend", "b", True, 900)
            reg = BackendRegistry(); reg.register(B("a", 4)); reg.register(B("b", 3))
            pref = route_preference(td, "你好", {}, reg, min_n=2)
        self.assertEqual(pref, "a")

    def test_failing_backends(self):
        from dgtf_super_agent.src.dgtf_arch.action_runtime import (
            ActionStats, failing_backends)
        with tempfile.TemporaryDirectory() as td:
            st = ActionStats(td)
            for _ in range(5):
                st.record("backend", "bad", False, 1000)
            for _ in range(5):
                st.record("backend", "good", True, 100)
            bad = failing_backends(td, min_n=4, max_success=0.4)
        self.assertIn("bad", bad)
        self.assertNotIn("good", bad)

    def test_backend_circuit_cooldown(self):
        from dgtf_super_agent.src.dgtf_arch.action_runtime import (
            ActionStats, failing_backends, reset_circuit)
        with tempfile.TemporaryDirectory() as td:
            st = ActionStats(td)
            for _ in range(5):
                st.record("backend", "bad", False, 1000)
            first = failing_backends(td, min_n=4, max_success=0.4,
                                     cooldown_s=1000)
            import json as _json, time as _time
            from pathlib import Path as _P
            cp = _P(td) / "dgtf_memory" / "sa_feedback" / "backend_circuit.json"
            _c = _json.loads(cp.read_text(encoding="utf-8"))
            _c["backends"]["bad"]["opened_at"] = _time.time() - 2000
            _c["backends"]["bad"]["next_probe_at"] = 0
            cp.write_text(_json.dumps(_c), encoding="utf-8")
            second = failing_backends(td, min_n=4, max_success=0.4,
                                      cooldown_s=1000)
            reset_circuit(td)
            third = failing_backends(td, min_n=4, max_success=0.4,
                                     cooldown_s=1000)
        self.assertIn("bad", first)
        self.assertNotIn("bad", second)
        self.assertIn("bad", third)

    def test_llm_app_read(self):
        from types import SimpleNamespace
        import json as _json
        class LLM:
            def chat(self, messages, **kw):
                return SimpleNamespace(content="", tool_calls=[
                    SimpleNamespace(function=SimpleNamespace(
                        name="app_read",
                        arguments=_json.dumps({"path": "/api/agent/status"})))])
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td, llm=LLM())
            out = rt.run("看看系统接口状态", mode="llm")
        self.assertTrue(out["ok"])
        self.assertEqual(out["actions"][0]["name"], "app_read")
        self.assertEqual(out["actions"][0]["path"], "/api/agent/status")

    def test_class_circuit(self):
        from dgtf_super_agent.src.dgtf_arch.action_runtime import (
            ActionStats, failing_backends, task_class)
        with tempfile.TemporaryDirectory() as td:
            st = ActionStats(td)
            for _ in range(5):
                st.record("backend_class", "bad|chat", False, 1000)
            chat_bad = failing_backends(td, min_n=4, max_success=0.4,
                                        task_cls="chat")
            tool_bad = failing_backends(td, min_n=4, max_success=0.4,
                                        task_cls="tool")
        self.assertEqual(task_class("你好"), "chat")
        self.assertIn("bad", chat_bad)
        self.assertNotIn("bad", tool_bad)

    def test_read_only_permission_blocks_command(self):
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td, permission="read-only")
            out = rt.run("执行命令: python --version", mode="auto")
        self.assertFalse(out["ok"])
        self.assertEqual(out["results"][0].get("blocked"),
                         "read_only_permission")

    def test_read_only_blocks_write_operation(self):
        from types import SimpleNamespace
        import json as _json
        class LLM:
            def chat(self, messages, **kw):
                return SimpleNamespace(content="", tool_calls=[
                    SimpleNamespace(function=SimpleNamespace(
                        name="app_operation",
                        arguments=_json.dumps({
                            "operation": "backup_create",
                            "args": {"password": "x"}})))])
        with tempfile.TemporaryDirectory() as td:
            rt = ActionRuntime(td, llm=LLM(), permission="read-only")
            out = rt.run("创建备份", mode="llm")
        self.assertFalse(out["ok"])
        self.assertEqual(out["results"][0].get("blocked"),
                         "read_only_operation")


if __name__ == "__main__":
    unittest.main()
