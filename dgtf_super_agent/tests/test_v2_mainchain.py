# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src.v2_mainchain import (SCHEMA, LANES,
                                          SuperAgentV2MainChain,
                                          review_is_negative)


class V2MainChainTests(unittest.TestCase):
    def test_run_without_review(self):
        chain = SuperAgentV2MainChain("测试任务")
        out = chain.run(lambda lane, ctx: {"output": "L" + lane})
        self.assertEqual(out["schema"], SCHEMA)
        self.assertEqual(out["status"], "done")
        self.assertEqual([x["lane"] for x in out["lanes"]], list(LANES))
        self.assertIn("L0", out["answer"])
        self.assertIn("Lall", out["answer"])

    def test_review_repair_pass(self):
        n = {"i": 0}
        def review(answer):
            n["i"] += 1
            return "复核未通过：答案不完整。" if n["i"] == 1 else "复核通过：任务已完成。"
        chain = SuperAgentV2MainChain("测试任务")
        out = chain.run(lambda lane, ctx: {"output": "O" + lane}, review,
                        lambda a, r: a + "\n补充。")
        self.assertEqual(out["status"], "done")
        self.assertEqual(out["review"]["review_repairs"], 1)
        self.assertTrue(out["review"]["reviews"][-1]["negative"] is False)

    def test_review_limit_blocks(self):
        chain = SuperAgentV2MainChain("测试任务")
        out = chain.run(lambda lane, ctx: {"output": "O" + lane},
                        lambda a: "复核未通过：任务未完成。",
                        lambda a, r: a + " 补充。")
        self.assertEqual(out["status"], "blocked")
        self.assertEqual(out["review"]["review_repairs"], 2)

    def test_persist(self):
        d = Path(tempfile.mkdtemp())
        chain = SuperAgentV2MainChain("测试任务")
        chain.run(lambda lane, ctx: {"output": "O" + lane})
        p = chain.persist(d / "run.json")
        self.assertTrue(Path(p).is_file())

    def test_negative_markers(self):
        self.assertTrue(review_is_negative("复核未通过：任务未完成。"))
        self.assertFalse(review_is_negative("复核通过：任务已完成。"))

    def test_workspace_chain(self):
        from dgtf_super_agent.src.v2_chain_runner import run_workspace_chain
        d = Path(tempfile.mkdtemp())
        (d / "README.md").write_text("Super-Agent workspace", encoding="utf-8")
        (d / "a.txt").write_text("a", encoding="utf-8")
        snap, path = run_workspace_chain("检查工作区", d, d / "runs")
        self.assertEqual(snap["status"], "done")
        self.assertEqual([x["lane"] for x in snap["lanes"]],
                         ["0", "1", "both", "all"])
        self.assertTrue(Path(path).is_file())
        self.assertIn("工作区文件", snap["answer"])

    def test_llm_phase_executor(self):
        from types import SimpleNamespace
        from dgtf_super_agent.src.v2_chain_tools import make_llm_review, make_phase_executor
        class FakeLLM:
            def chat(self, messages, **kw):
                text = "\n".join(str(m.get("content") or "") for m in messages)
                if "最终复核器" in text:
                    return SimpleNamespace(content="复核通过：任务已完成。", tool_calls=[])
                return SimpleNamespace(content="阶段输出", tool_calls=[])
        d = Path(tempfile.mkdtemp())
        chain = SuperAgentV2MainChain("测试任务")
        ex = make_phase_executor(FakeLLM(), d, "测试任务")
        out = chain.run(ex, make_llm_review(FakeLLM()))
        self.assertEqual(out["status"], "done")
        self.assertIn("阶段输出", out["answer"])

    def test_run_llm_chain_injected(self):
        from types import SimpleNamespace
        from dgtf_super_agent.src.v2_chain_runner import run_llm_chain
        class FakeLLM:
            def chat(self, messages, **kw):
                text = "\n".join(str(m.get("content") or "") for m in messages)
                if "最终复核器" in text:
                    return SimpleNamespace(content="复核通过：任务已完成。", tool_calls=[])
                return SimpleNamespace(content="LLM 阶段输出", tool_calls=[])
        d = Path(tempfile.mkdtemp())
        snap, path = run_llm_chain("测试", d, d / "runs", llm=FakeLLM())
        self.assertEqual(snap["status"], "done")
        self.assertIn("LLM 阶段输出", snap["answer"])
        self.assertTrue(Path(path).is_file())

    def test_lane_error_marks_error(self):
        chain = SuperAgentV2MainChain("测试任务")
        out = chain.run(lambda lane, ctx: ({"status": "error", "error": "boom"}
                                           if lane == "1" else {"output": "O" + lane}))
        self.assertEqual(out["status"], "error")
        self.assertTrue(out.get("errors"))

    def test_auto_falls_back_when_llm_fails(self):
        from types import SimpleNamespace
        from dgtf_super_agent.src.v2_chain_runner import run_auto_chain
        class BadLLM:
            def chat(self, messages, **kw):
                raise RuntimeError("no model")
        d = Path(tempfile.mkdtemp())
        (d / "README.md").write_text("x", encoding="utf-8")
        snap, path = run_auto_chain("检查工作区", d, d / "runs", llm=BadLLM())
        self.assertEqual(snap["mode"], "workspace")
        self.assertTrue(snap.get("fallback_reason"))
        self.assertEqual(snap["status"], "done")

    def test_lane_retry(self):
        calls = {"n": 0}
        def ex(lane, ctx):
            if lane == "1":
                calls["n"] += 1
                if calls["n"] == 1:
                    return {"status": "error", "error": "transient"}
            return {"output": "O" + lane}
        chain = SuperAgentV2MainChain("测试任务")
        out = chain.run(ex)
        self.assertEqual(out["status"], "done")
        self.assertTrue(any(e.get("type") == "layer_retry" for e in out["trace"]))
        self.assertEqual([x["lane"] for x in out["lanes"]],
                         ["0", "1", "both", "all"])

    def test_task_aware_workspace(self):
        from dgtf_super_agent.src.v2_chain_runner import run_workspace_chain
        d = Path(tempfile.mkdtemp())
        (d / "README.md").write_text("TARGET README CONTENT", encoding="utf-8")
        (d / "notes.txt").write_text("Super-Agent marker", encoding="utf-8")
        snap, _ = run_workspace_chain("读取 README.md 并搜索 Super-Agent", d, d / "runs")
        self.assertEqual(snap["status"], "done")
        self.assertIn("TARGET README CONTENT", snap["answer"])

    def test_source_has_no_b_import(self):
        src = Path(__file__).resolve().parents[1] / "src" / "v2_mainchain.py"
        for line in src.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            self.assertFalse(stripped.startswith("import dgtf"),
                             "must not import DGTF production chain")
            self.assertFalse(stripped.startswith("from dgtf"),
                             "must not import DGTF production chain")


if __name__ == "__main__":
    unittest.main()
