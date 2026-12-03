# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa.arch import audit, contracts, output, publication


class TestOutput(unittest.TestCase):
    def _engine(self, answer="答", evidence=None, uncertainty=None):
        return {"name": "backend_chain", "ok": True, "answer": answer,
                "backend": "remote", "stop_reason": "ok",
                "lanes": {"1": {"lane": "1", "status": "done", "output": answer}},
                "evidence": evidence or [], "meta": {"uncertainty": uncertainty or []}}

    def test_hybrid_preserves_plain_answer(self):
        out = output.schedule(self._engine("原始答案"))
        self.assertEqual(out["final"], "原始答案")
        self.assertEqual(out["mode"], "hybrid")

    def test_hybrid_appends_citation(self):
        out = output.schedule(self._engine("答", evidence=[
            {"url": "https://example.com/a", "tool": "web_search"}]))
        self.assertIn("补充证据", out["final"])
        self.assertIn("https://example.com/a", out["final"])

    def test_process_and_placeholder_detected(self):
        self.assertTrue(output.looks_process("我先读一下文件"))
        self.assertTrue(output.looks_placeholder("mission xxx done"))
        self.assertFalse(output.looks_placeholder("这是正常答案"))

    def test_verified_false_for_empty(self):
        out = output.schedule(self._engine(""))
        self.assertFalse(out["verified"])
        self.assertEqual(out["stages"]["verify"]["status"], "fail")


class TestAudit(unittest.TestCase):
    def test_pre_input_empty_task_fails(self):
        rep = audit.pre_input({"task": "", "session_id": "s"}, {})
        self.assertEqual(rep["status"], "fail")

    def test_pre_output_write_without_tools_fails(self):
        eng = {"name": "backend_chain", "ok": True, "answer": "已修改",
               "lanes": {"1": {"output": "已修改"}}, "tools": 0}
        out = output.schedule(eng)
        plan = {"decision": {"write_intent": True}, "request": {"ctx": {}}}
        rep = audit.pre_output(out, eng, plan)
        self.assertEqual(rep["status"], "fail")

    def test_aggregate_requires_five_stages(self):
        agg = audit.aggregate({"pre_input": contracts.audit_report(
            "pre_input", [{"id": "x", "status": "pass"}])})
        self.assertTrue(agg["blocking"])

    def test_post_output_missing_files(self):
        d = Path(tempfile.mkdtemp())
        rep = audit.post_output(d)
        self.assertEqual(rep["status"], "fail")


class TestPublication(unittest.TestCase):
    def test_stage_then_publish(self):
        root = Path(tempfile.mkdtemp())
        st = publication.stage(root, "sa-pub1", {
            "answer.md": "答案",
            "run.json": {"run_id": "sa-pub1", "created_at": 1.0},
            "trace.ndjson": "{}"})
        reports = {sid: contracts.audit_report(sid, [{"id": "x", "status": "pass"}])
                   for sid in contracts.STAGE_IDS}
        # post_output 需要真实文件检查，这里单独跑
        reports["post_output"] = audit.post_output(st["stage_dir"])
        pub = publication.publish(st["stage_dir"], reports)
        self.assertTrue(pub["published"])
        self.assertTrue((Path(pub["final_dir"]) / "answer.md").is_file())

    def test_block_on_fail(self):
        root = Path(tempfile.mkdtemp())
        st = publication.stage(root, "sa-pub2", {"answer.md": "", "run.json": {}})
        reports = {sid: contracts.audit_report(sid, [{"id": "x", "status": "fail"}])
                   for sid in contracts.STAGE_IDS}
        pub = publication.publish(st["stage_dir"], reports)
        self.assertFalse(pub["published"])
        self.assertTrue((Path(st["stage_dir"]) / "BLOCKED.json").is_file())

    def test_path_traversal_is_sanitized(self):
        root = Path(tempfile.mkdtemp())
        st = publication.stage(root, "../../escape", {"answer.md": "x"})
        self.assertIn("super_agent_runs", st["stage_dir"])
        self.assertNotIn("..", st["stage_dir"])


if __name__ == "__main__":
    unittest.main()
