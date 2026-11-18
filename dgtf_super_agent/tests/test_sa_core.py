# -*- coding: utf-8 -*-
import unittest
from unittest import mock

from dgtf_super_agent.src.dgtf_arch import sa_core


class FakeLLM:
    def chat(self, msgs, **kw):
        return {"content": "ok"}


class TestSACore(unittest.TestCase):
    def _native(self, answer="今天是 2026-11-18", status="done"):
        return {"status": status, "answer": answer, "control_plane":
                "layer_scheduler", "route": ["1", "all"], "results": {},
                "steps": 2, "jump_count": 0, "budget": {}, "error": ""}

    def test_answer_class_uses_native_runtime(self):
        with mock.patch.object(sa_core, "_llm", return_value=FakeLLM()), \
             mock.patch.object(sa_core, "_native_run",
                               return_value=self._native()) as nr:
            out = sa_core.run_core(
                {"capability_class": "answer",
                 "request": {"task": "今天日期是多少"}, "budget": {}},
                {"autonomy": "full"})
        self.assertEqual(out["name"], "sa_core")
        self.assertTrue(out["ok"])
        self.assertEqual(out["meta"]["native_control"], "layer_scheduler")
        self.assertEqual(nr.call_args.args[4], ("1", "all"))

    def test_tools_class_runs_tool_operation_then_native(self):
        with mock.patch.object(sa_core, "_llm", return_value=FakeLLM()), \
             mock.patch.object(sa_core, "_tool_loop",
                               return_value=("工具答案", [{"title": "tool:read"}])), \
             mock.patch.object(sa_core, "_native_run",
                               return_value={"status": "partial", "answer": "",
                                             "control_plane": "layer_scheduler",
                                             "results": {}, "error": ""}):
            out = sa_core.run_core(
                {"capability_class": "tools",
                 "request": {"task": "读取 README"}, "budget": {}},
                {"autonomy": "full"})
        self.assertTrue(out["ok"])
        self.assertEqual(out["answer"], "工具答案")
        self.assertEqual(out["tools"], 1)


if __name__ == "__main__":
    unittest.main()
