# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dgtf_super_agent.src.dgtf_arch import sa_core
from dgtf_super_agent.src.dgtf_arch import action_governor as _ag


class FakeLLM:
    def chat(self, msgs, **kw):
        return {"content": "ok"}


class AnsLLM:
    def chat(self, msgs, **kw):
        return {"content": "2026-11-18"}


class TestSACore(unittest.TestCase):
    def _native(self, answer="今天是 2026-11-18", status="done"):
        return {"status": status, "answer": answer, "control_plane":
                "layer_scheduler", "route": ["1", "all"], "results": {},
                "steps": 2, "jump_count": 0, "budget": {}, "error": ""}

    def test_answer_class_is_fast_no_layers(self):
        with mock.patch.object(sa_core, "_llm", return_value=AnsLLM()), \
             mock.patch.object(sa_core, "_evidence_first_result",
                               return_value=None), \
             mock.patch.object(sa_core, "_native_run") as nr:
            out = sa_core.run_core(
                {"capability_class": "answer",
                 "request": {"task": "今天日期是多少"}, "budget": {}},
                {"autonomy": "full"})
        self.assertEqual(out["name"], "sa_core")
        self.assertTrue(out["ok"])
        self.assertEqual(out["answer"], "2026-11-18")
        self.assertEqual(out["meta"]["native_control"], "fast_answer")
        nr.assert_not_called()

    def test_tools_class_uses_native_with_tool_executor(self):
        with mock.patch.object(sa_core, "_llm", return_value=FakeLLM()), \
             mock.patch.object(_ag, "handle", return_value=None), \
             mock.patch.object(sa_core, "_native_run",
                               return_value=self._native("README 第一行")) as nr:
            out = sa_core.run_core(
                {"capability_class": "tools",
                 "request": {"task": "读取 README"}, "budget": {}},
                {"autonomy": "full", "fast_tool": False})
        self.assertTrue(out["ok"])
        self.assertEqual(out["answer"], "README 第一行")
        self.assertEqual(type(nr.call_args.args[2]).__name__,
                         "NativeToolExecutor")
        self.assertIn("tools", out["meta"]["layer_map"])
        self.assertIn("backends", out["meta"]["layer_map"])

    def test_planner_dag_is_executed_inside_core(self):
        class DagLLM:
            def chat(self, msgs, **kw):
                return {"content": "synthesis"}
        native = {"status": "done", "answer": "research", "ok": True,
                  "control_plane": "layer_scheduler", "results": {},
                  "error": ""}
        plan = {"orchestration": {"nodes": [
            {"id": "n1", "engine": "dgtf_native",
             "capability": "research", "instruction": "研究",
             "depends_on": []},
            {"id": "n2", "engine": "backend_chain",
             "capability": "synthesis", "instruction": "综合",
             "depends_on": ["n1"]},
        ]}}
        with mock.patch.object(sa_core, "_llm", return_value=DagLLM()):
            with mock.patch.object(sa_core, "_native_run", return_value=native):
                out = sa_core.run_core(
                    dict(plan, capability_class="tools",
                         request={"task": "复杂任务"}, budget={}),
                    {"autonomy": "full"})
        self.assertEqual(out["meta"]["dag"]["nodes"][0]["status"], "done")
        self.assertEqual(out["answer"], "synthesis")

    def test_independent_dag_nodes_run_parallel(self):
        class L:
            def chat(self, msgs, **kw):
                return {"content": "ok"}
        native = {"status": "done", "answer": "node", "ok": True,
                  "control_plane": "layer_scheduler", "results": {},
                  "error": ""}
        plan = {"orchestration": {"nodes": [
            {"id": "a", "engine": "dgtf_native", "capability": "read",
             "instruction": "read a", "depends_on": []},
            {"id": "b", "engine": "dgtf_native", "capability": "read",
             "instruction": "read b", "depends_on": []},
        ]}}
        with mock.patch.object(sa_core, "_llm", return_value=L()),              mock.patch.object(sa_core, "_native_run", return_value=native):
            out = sa_core.run_core(
                dict(plan, capability_class="tools",
                     request={"task": "read both"}, budget={}),
                {"autonomy": "full", "fast_tool": False,
                 "dag_parallel": True})
        self.assertTrue(out["ok"])
        self.assertGreaterEqual(out["meta"]["dag"]["parallel_batches"], 1)


class OptionalBackend:
    name = "stub_optional"
    kind = "chat"
    capabilities = ("chat",)
    cost = 0
    quality = 2

    def __init__(self, answer="来自可选后端", ok=True):
        self.answer = answer
        self.ok = ok
        self.calls = 0

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        from dgtf_super_agent.src.backend_dispatch import BackendResult
        self.calls += 1
        return BackendResult(self.ok, answer=self.answer, note="stub")


class TestOptionalBackendsInDefaultBrain(unittest.TestCase):
    def _registry(self, backend):
        from dgtf_super_agent.src.backend_dispatch import BackendRegistry
        reg = BackendRegistry()
        reg.register(backend)
        return reg

    def test_no_llm_uses_optional_backend(self):
        backend = OptionalBackend("stub answer")
        reg = self._registry(backend)
        with mock.patch.object(sa_core, "_llm", return_value=None):
            out = sa_core.run_core(
                {"capability_class": "answer",
                 "request": {"task": "无LLM路径-%s" % id(backend)}, "budget": {}},
                {"backend_registry": reg})
        self.assertTrue(out["ok"])
        self.assertEqual(out["answer"], "stub answer")
        self.assertTrue(out["meta"]["optional_backends"])
        self.assertEqual(backend.calls, 1)

    def test_llm_failure_falls_back_to_optional_backend(self):
        backend = OptionalBackend("fallback answer")
        reg = self._registry(backend)

        class BrokenLLM:
            def chat(self, msgs, **kw):
                raise RuntimeError("remote down")

        with mock.patch.object(sa_core, "_llm", return_value=BrokenLLM()):
            out = sa_core.run_core(
                {"capability_class": "answer",
                 "request": {"task": "无LLM路径-%s" % id(backend)}, "budget": {}},
                {"backend_registry": reg})
        self.assertTrue(out["ok"])
        self.assertEqual(out["answer"], "fallback answer")
        self.assertEqual(backend.calls, 1)

    def test_llm_success_does_not_call_optional_backend(self):
        backend = OptionalBackend("should not use")
        reg = self._registry(backend)
        with mock.patch.object(sa_core, "_llm", return_value=AnsLLM()),              mock.patch.object(sa_core, "_native_run") as nr:
            out = sa_core.run_core(
                {"capability_class": "answer",
                 "request": {"task": "无LLM路径-%s" % id(backend)}, "budget": {}},
                {"backend_registry": reg})
        self.assertTrue(out["ok"])
        self.assertEqual(out["answer"], "2026-11-18")
        self.assertEqual(backend.calls, 0)
        nr.assert_not_called()


    def test_native_layer_falls_back_to_optional_backend(self):
        backend = OptionalBackend("native optional answer")
        reg = self._registry(backend)
        with mock.patch.object(sa_core, "_llm", return_value=None),              mock.patch("dgtf_super_agent.src.dgtf_native.executor._llm_from_ctx",
                        return_value=None):
            out = sa_core.run_core(
                {"capability_class": "tools",
                 "request": {"task": "研究这个机制"}, "budget": {}},
                {"backend_registry": reg, "permission": "read-only"})
        self.assertTrue(out["ok"])
        self.assertEqual(out["meta"]["native_control"], "layer_scheduler")
        used = out["meta"]["optional_native_layers"]
        self.assertTrue(used)
        self.assertIn("1", [x.get("layer") for x in used])
        self.assertIn("all", [x.get("layer") for x in used])


    def test_refusal_escalates_to_optional_backend(self):
        backend = OptionalBackend("capability fallback answer")
        reg = self._registry(backend)

        class RefuseLLM:
            def chat(self, msgs, **kw):
                return {"content": "我无法访问实时信息，也没有工具"}

        with mock.patch.object(sa_core, "_llm", return_value=RefuseLLM()), \
             mock.patch.object(_ag, "handle", return_value=None), \
             mock.patch.object(sa_core, "_evidence_first_result",
                               return_value=None):
            out = sa_core.run_core(
                {"capability_class": "answer",
                 "request": {"task": "读取 README 并回答第一行"},
                 "budget": {}},
                {"backend_registry": reg})
        self.assertTrue(out["ok"])
        self.assertEqual(out["answer"], "capability fallback answer")
        self.assertTrue((out.get("meta") or {}).get("quality_escalation"))
        self.assertEqual((out.get("meta") or {}).get("optional_backend"),
                         "stub_optional")

    def test_good_answer_does_not_escalate(self):
        backend = OptionalBackend("should not use")
        reg = self._registry(backend)
        with mock.patch.object(sa_core, "_llm", return_value=AnsLLM()), \
             mock.patch.object(sa_core, "_evidence_first_result",
                               return_value=None):
            out = sa_core.run_core(
                {"capability_class": "answer",
                 "request": {"task": "今天日期是多少"}, "budget": {}},
                {"backend_registry": reg})
        self.assertEqual(out["answer"], "2026-11-18")
        self.assertEqual(backend.calls, 0)

    def test_force_requested_write_creates_file_and_evidence(self):
        with tempfile.TemporaryDirectory() as td:
            path, note, ev = sa_core._force_requested_write(
                "在工作区 tmp 目录创建文件 sa_real_write.txt，内容为 hello-from-SA",
                "", {"root": td, "permission": "workspace-write"})
            self.assertEqual(path, "tmp/sa_real_write.txt")
            self.assertIn("已写入", note)
            self.assertTrue((Path(td) / path).is_file())
            self.assertEqual((Path(td) / path).read_text(encoding="utf-8"),
                             "hello-from-SA")
            self.assertEqual(ev.get("tool"), "write_file")
            self.assertTrue(ev.get("ok"))
            self.assertTrue(ev.get("verified"))
            self.assertEqual(len(ev.get("sha256") or ""), 64)


    def test_fast_explicit_write_skips_llm(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(sa_core, "_llm") as llm:
                out = sa_core.run_core(
                    {"capability_class": "write",
                     "request": {"task": "创建文件 tmp/fast.txt，内容为 fast"},
                     "budget": {}},
                    {"root": td, "permission": "workspace-write"})
            llm.assert_not_called()
            self.assertTrue(out.get("ok"))
            self.assertIn(out.get("meta", {}).get("native_control"),
                          ("fast_write", "action_governor"))
            self.assertEqual(out.get("tools"), 1)
            self.assertEqual((Path(td) / "tmp/fast.txt").read_text(
                encoding="utf-8"), "fast")


    def test_force_write_refuses_source_paths(self):
        with tempfile.TemporaryDirectory() as td:
            for task in ("修复 dgtf_app/server.py 的发布阻断",
                         "写入 dgtf_super_agent/src/x.py，内容为 bad"):
                path, note, ev = sa_core._force_requested_write(
                    task, "", {"root": td, "permission": "workspace-write"})
                self.assertEqual(path, "")
                self.assertIsNone(ev)
            self.assertFalse((Path(td) / "dgtf_app" / "server.py").exists())
            self.assertFalse((Path(td) / "dgtf_super_agent").exists())


    def test_force_write_rejects_traversal(self):
        with tempfile.TemporaryDirectory() as td:
            path, note, ev = sa_core._force_requested_write(
                "创建文件 tmp/../evil.txt，内容为 bad", "",
                {"root": td, "permission": "workspace-write"})
            self.assertEqual(path, "")
            self.assertIsNone(ev)
            self.assertFalse((Path(td) / "evil.txt").exists())

    def test_close_sheet_alias_recognized(self):
        from dgtf_super_agent.src.dgtf_arch import app_ops
        self.assertEqual(app_ops.detect_operation("回到主对话")[0],
                         "close_sheet")


    def test_force_write_preserves_spaces_in_content(self):
        with tempfile.TemporaryDirectory() as td:
            path, note, ev = sa_core._force_requested_write(
                "写入 tmp/report.md，内容为 passed=40 skipped=9 failed=0",
                "", {"root": td, "permission": "workspace-write"})
            self.assertTrue(path)
            self.assertEqual((Path(td) / path).read_text(encoding="utf-8"),
                             "passed=40 skipped=9 failed=0")


if __name__ == "__main__":
    unittest.main()
