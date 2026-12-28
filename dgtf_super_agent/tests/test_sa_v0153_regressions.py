# -*- coding: utf-8 -*-
"""SA V0.15.3 判据：自反馈 RL 不升级 answer 类 + 迁移残留修复。

覆盖：
  A：Q 表推荐 native 时，answer 类任务仍走 fast_answer（不调用 native）；
     action 类仍允许 RL 推荐 native。
  B：github_desktop_guard 白名单指向迁移后的 dgtf_engine/sa/。
  C：mcp_call 工具不存在时也返回 mcp 失败证据（非空 evidence）。
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import dynamic_orchestrator as dyn


class _AnsLLM:
    def chat(self, msgs, **kw):
        return {"content": "2026-11-18"}


class TestFeedbackRLAnswerGuard(unittest.TestCase):
    def _rec(self, action="native"):
        return {"action": action, "q": 0.9, "visits": 100,
                "state": "answer|answer"}

    def test_answer_class_not_promoted_to_native(self):
        orch = dyn.DynamicOrchestrator(None, root=".")
        plan = {"mode": "native", "layers": ["1", "all"],
                "task_class": "answer", "reason": "model"}
        with mock.patch("dgtf_engine.sa.feedback_memory.FeedbackMemory.recommend",
                        return_value=self._rec("native")):
            out = orch.optimize(plan, "用一句话解释缓存是什么",
                                {"capability_class": "answer"})
        self.assertEqual(out.get("mode"), "answer")
        self.assertEqual(out.get("layers"), [])
        self.assertNotIn("feedback_rl:native", str(out.get("reason") or ""))

    def test_answer_class_allows_rl_fast_tool_choice(self):
        orch = dyn.DynamicOrchestrator(None, root=".")
        plan = {"mode": "flash", "layers": [], "task_class": "answer",
                "reason": "model"}
        with mock.patch("dgtf_engine.sa.feedback_memory.FeedbackMemory.recommend",
                        return_value=self._rec("fast_tool")):
            out = orch.optimize(plan, "用一句话解释缓存是什么",
                                {"capability_class": "answer"})
        self.assertIn(out.get("mode"), ("answer", "fast_tool"))
        self.assertEqual(out.get("mode"), "fast_tool")

    def test_action_class_still_promotes_native(self):
        # action 类固定 native（optimizer 强制）；RL 在普通 qa 类仍可推 native
        orch = dyn.DynamicOrchestrator(None, root=".")
        plan = {"mode": "answer", "layers": [], "task_class": "qa",
                "reason": "model"}
        with mock.patch("dgtf_engine.sa.feedback_memory.FeedbackMemory.recommend",
                        return_value=self._rec("native")):
            out = orch.optimize(plan, "随便聊聊这个模块",
                                {"capability_class": "execute"})
        self.assertEqual(out.get("mode"), "native")
        self.assertIn("feedback_rl:native", str(out.get("reason") or ""))

    def test_run_core_answer_stays_fast_with_rl_native(self):
        from dgtf_engine.sa import sa_core
        with mock.patch.object(sa_core, "_llm", return_value=_AnsLLM()), \
             mock.patch.object(sa_core, "_evidence_first_result",
                               return_value=None), \
             mock.patch.object(sa_core, "_native_run") as nr, \
             mock.patch("dgtf_engine.sa.feedback_memory.FeedbackMemory.recommend",
                        return_value=self._rec("native")):
            out = sa_core.run_core(
                {"capability_class": "answer",
                 "request": {"task": "用一句话解释缓存是什么-v153-%s" % id(self)},
                 "budget": {}},
                {"autonomy": "full"})
        self.assertTrue(out.get("ok"))
        self.assertEqual(out.get("answer"), "2026-11-18")
        self.assertEqual((out.get("meta") or {}).get("native_control"),
                         "fast_answer")
        nr.assert_not_called()


class TestGithubGuardAllowlist(unittest.TestCase):
    def test_sa_engine_path_allowed_and_stale_prefix_rejected(self):
        from dgtf_engine.sa import github_desktop_guard as g
        self.assertTrue(g._safe("dgtf_engine/sa/self_kernel.py"))
        self.assertTrue(g._safe("dgtf_engine/sa/arch/action_governor.py"))
        self.assertFalse(g._safe("dgtf_super_agent/src/legacy.py"))
        self.assertFalse(g._safe("_autofix.py"))
        self.assertFalse(g._safe("output/report.md"))


class TestMcpFailureEvidence(unittest.TestCase):
    def test_missing_mcp_tool_returns_failure_evidence(self):
        from dgtf_engine.sa.arch import action_governor as ag
        with mock.patch("dgtf_engine.sa.mcp_client.build_external_tools",
                        return_value=({}, [])):
            ok, text, ev, _a, _r = ag._exec(
                "mcp_call",
                {"server": "sa-desktop", "tool": "desktop_shell",
                 "arguments": {}},
                {"permission": "danger-full-access",
                 "session_id": "sa-v153-mcp", "root": "."})
        self.assertFalse(ok, str(text)[:120])
        self.assertTrue(any(e.get("type") == "mcp" and e.get("ok") is False
                            and e.get("error") == "tool_not_found"
                            for e in ev), str(ev)[:300])


class TestMigrationPaths(unittest.TestCase):
    def test_mcp_config_modules_exist(self):
        import importlib
        from pathlib import Path
        root = Path(__file__).resolve().parents[2]
        d = json.loads((root / "configs" / "mcp_desktop.json").read_text(
            encoding="utf-8"))
        s = json.loads((root / "configs" / "mcp_sa.json").read_text(
            encoding="utf-8"))
        d_args = list(d["servers"]["sa-desktop"]["args"])
        s_args = list(s["servers"]["sa-meta-dgtf"]["args"])
        self.assertIn("dgtf_engine.sa.sa_desktop_mcp", d_args)
        self.assertIn("dgtf_engine.sa.sa_mcp_server", s_args)
        importlib.import_module("dgtf_engine.sa.sa_desktop_mcp")
        importlib.import_module("dgtf_engine.sa.sa_mcp_server")

    def test_capability_audit_checks_new_module_prefix(self):
        from dgtf_engine.sa import capability_audit as ca
        src = (Path(ca.__file__).read_text(encoding="utf-8"))
        self.assertIn('_module("dgtf_engine.sa." + m)', src)
        self.assertNotIn("dgtf_super_agent.src.", src)
        ck = ca._module("dgtf_engine.sa.sa_mcp_server")
        self.assertTrue(ck.get("ok"), ck)


if __name__ == "__main__":
    unittest.main()
