# -*- coding: utf-8 -*-
import tempfile
import shutil
import unittest
from pathlib import Path

from meta_dgtf_agent.contracts import ToolCall, ToolSpec
from meta_dgtf_agent.llm import OpenAICompatibleClient
from meta_dgtf_agent.runtime import DryRunExecutor, SimpleToolRegistry
from meta_dgtf_agent.sandbox import SafeToolRegistry, ToolPermissionPolicy
from meta_dgtf_agent.service import AgentService


class TestSandboxService(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.reg = SimpleToolRegistry()
        self.reg.register(ToolSpec("echo", "echo"), lambda x="": "E:" + x)
        self.reg.register(ToolSpec("rm", "danger"), lambda path="": "DEL:" + path)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_llm_client_body(self):
        c = OpenAICompatibleClient(base_url="https://example.invalid/v1",
                                   model="m", api_key_env="NOPE")
        self.assertEqual(c.url, "https://example.invalid/v1/chat/completions")
        b = c.body("s", "u", json_mode=True)
        self.assertEqual(b["model"], "m")
        self.assertEqual(b["response_format"]["type"], "json_object")

    def test_policy_deny_approval_budget(self):
        base = SimpleToolRegistry()
        base.register(ToolSpec("echo", "echo"), lambda x="": "E:" + x)
        p = ToolPermissionPolicy(allow={"echo"}, deny={"rm"},
                                 require_approval=set(), max_calls=1)
        safe = SafeToolRegistry(base, p, approve=lambda call: False)
        r = safe.call(ToolCall("echo", {"x": "a"}))
        self.assertTrue(r.ok)
        r2 = safe.call(ToolCall("echo", {"x": "b"}))
        self.assertFalse(r2.ok)
        self.assertIn("budget", r2.error)
        p2 = ToolPermissionPolicy(allow={"echo"}, require_approval={"echo"})
        safe2 = SafeToolRegistry(base, p2, approve=lambda call: False)
        r3 = safe2.call(ToolCall("echo", {"x": "a"}))
        self.assertFalse(r3.ok)
        self.assertEqual(r3.error, "approval_required")

    def test_v2_loader(self):
        try:
            from meta_dgtf_agent.v2_loader import load_v2_executor
            from pathlib import Path as _P
            ex = load_v2_executor(project_root=_P(__file__).resolve().parent.parent,
                                  llm=object())
            self.assertTrue(hasattr(ex, "execute"))
        except ImportError:
            self.skipTest("dgtf_v2 unavailable")

    def test_service_dry_run(self):
        svc = AgentService(DryRunExecutor(), state_dir=self.tmp / "state")
        report = svc.run("服务边界测试")
        self.assertEqual(report["schema"], "meta_dgtf_agent.report.v1")
        self.assertEqual(report["status"], "done")
        self.assertEqual(len(report["steps"]), 4)
        self.assertTrue((self.tmp / "state" / "report.json").is_file())


if __name__ == "__main__":
    unittest.main()
