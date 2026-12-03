# -*- coding: utf-8 -*-
import tempfile
import threading
import time
import unittest

from dgtf_super_agent.src.autonomous import AutonomousPhaseExecutor


class T:
    root = "."
    permission = "workspace-write"
    calls = 0
    tool_cache_hits = 0
    tool_cache_misses = 0
    def specs(self):
        return []
    def call(self, name, args):
        self.calls += 1
        return {"ok": True, "output": "done"}


class TestApprovalGate(unittest.TestCase):
    def _exec(self, td):
        return AutonomousPhaseExecutor(None, type("TT", (T,), {"root": td})(),
                                       "审批测试", lambda ev: None,
                                       approval_mode="ask")

    def test_approved(self):
        with tempfile.TemporaryDirectory() as td:
            from dgtf_engine.sa.autonomy.safety import ApprovalStore
            st = ApprovalStore(td)

            def _emit(ev):
                if ev.get("type") == "approval_requested":
                    st.decide(ev.get("approval_id") or "", True, "test")
            ex = AutonomousPhaseExecutor(None, type("TT", (T,), {"root": td})(),
                                         "审批测试", _emit, approval_mode="ask")
            self.assertTrue(ex._request_approval("write_file", {"path": "x"}))

    def test_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            from dgtf_engine.sa.autonomy.safety import ApprovalStore
            st = ApprovalStore(td)

            def _emit(ev):
                if ev.get("type") == "approval_requested":
                    st.decide(ev.get("approval_id") or "", False, "test")
            ex = AutonomousPhaseExecutor(None, type("TT", (T,), {"root": td})(),
                                         "审批测试", _emit, approval_mode="ask")
            self.assertFalse(ex._request_approval("write_file", {"path": "x"}))

    def test_call_tool_denied_without_approval(self):
        with tempfile.TemporaryDirectory() as td:
            ex = self._exec(td)
            ex._request_approval = lambda name, args: False
            out = ex._call_tool("write_file", {"path": "x", "content": "y"})
            self.assertFalse(out.get("ok"))
            self.assertEqual(out.get("error"), "approval_denied")

    def test_call_tool_approved_executes(self):
        with tempfile.TemporaryDirectory() as td:
            ex = self._exec(td)
            ex._request_approval = lambda name, args: True
            out = ex._call_tool("write_file", {"path": "x", "content": "y"})
            self.assertTrue(out.get("ok"))
            self.assertEqual(out.get("output"), "done")

    def test_subagent_tool_uses_parent_approval_gate(self):
        with tempfile.TemporaryDirectory() as td:
            class Sub:
                def __init__(self):
                    self.calls = 0
                def call(self, name, args):
                    self.calls += 1
                    return {"ok": True, "output": "sub"}
            ex = self._exec(td)
            sub = Sub()
            ex._request_approval = lambda name, args: False
            out = ex._call_subagent_tool(sub, "write_file", {"path": "x"})
            self.assertFalse(out.get("ok"))
            self.assertEqual(out.get("error"), "approval_denied")
            self.assertEqual(sub.calls, 0)
            ex._request_approval = lambda name, args: True
            out2 = ex._call_subagent_tool(sub, "write_file", {"path": "x"})
            self.assertTrue(out2.get("ok"))
            self.assertEqual(sub.calls, 1)


if __name__ == "__main__":
    unittest.main()
