# -*- coding: utf-8 -*-
import unittest
from types import SimpleNamespace

from dgtf_super_agent.src.context_budget import (
    adaptive_tool_char_budget, compacted_tool_stats, context_pressure,
    estimate_tokens, load_policy, prune_messages, prune_text)
from dgtf_engine.sa.autonomous import AutonomousPhaseExecutor


class TestContextBudget(unittest.TestCase):
    def test_estimate_tokens_deterministic(self):
        self.assertEqual(estimate_tokens(""), 0)
        self.assertGreater(estimate_tokens("中文中文"), estimate_tokens("abcd"))
        self.assertEqual(estimate_tokens("abcd"), 1)

    def test_prune_text_short_unchanged(self):
        self.assertEqual(prune_text("abc", 500), "abc")

    def test_prune_text_keeps_head_middle_tail_and_marker(self):
        text = "HEAD" + "x" * 5000 + "MID" + "y" * 5000 + "TAIL"
        out = prune_text(text, 1200)
        self.assertLess(len(out), len(text))
        self.assertIn("SA context pruned", out)
        self.assertTrue(out.startswith("HEAD"))
        self.assertTrue(out.endswith("TAIL"))
        self.assertIn("MID", out)

    def test_prune_messages_keeps_recent_and_does_not_mutate_input(self):
        old = "A" * 4000
        recent = "B" * 4000
        msgs = [
            {"role": "system", "content": "s"},
            {"role": "tool", "tool_call_id": "1", "content": old},
            {"role": "assistant", "content": "a"},
            {"role": "tool", "tool_call_id": "2", "content": recent},
            {"role": "tool", "tool_call_id": "3", "content": "C" * 4000},
        ]
        out, st = prune_messages(msgs, keep_recent_tool_results=2,
                                 max_tool_result_chars=500,
                                 max_total_tool_chars=4000)
        self.assertIsNot(msgs, out)
        self.assertEqual(msgs[1]["content"], old)  # 输入不被修改
        self.assertIn("SA context pruned", out[1]["content"])
        self.assertEqual(out[3]["content"], recent)
        self.assertEqual(out[4]["content"], "C" * 4000)
        self.assertGreaterEqual(st["pruned"], 1)
        self.assertGreater(st["before_chars"], st["after_chars"])

    def test_prune_messages_dedupes_old_duplicate(self):
        dup = "D" * 3000
        msgs = [
            {"role": "tool", "tool_call_id": "1", "content": dup},
            {"role": "tool", "tool_call_id": "2", "content": dup},
            {"role": "tool", "tool_call_id": "3", "content": "recent"},
        ]
        out, st = prune_messages(msgs, keep_recent_tool_results=1,
                                 max_tool_result_chars=400,
                                 max_total_tool_chars=3000)
        self.assertGreaterEqual(st["deduped"], 1)
        self.assertIn("duplicate tool result", out[1]["content"])

    def test_compacted_tool_stats(self):
        msgs = [{"role": "tool", "content": "x" * 100},
                {"role": "assistant", "content": "y"}]
        st = compacted_tool_stats(msgs)
        self.assertEqual(st["tool_messages"], 1)
        self.assertEqual(st["tool_chars"], 100)
        self.assertGreater(st["estimated_tokens"], 0)

    def test_load_policy_reads_project_policy(self):
        p = load_policy()
        self.assertEqual(p["keep_recent_tool_results"], 2)
        self.assertEqual(p["max_tool_result_chars"], 2400)
        self.assertEqual(p["max_total_tool_chars"], 16000)
        self.assertTrue(str(p.get("path") or "").endswith("sa_context_policy.json"))
        self.assertEqual(p["dsh_baseline"]["threshold_chars"], 8192)

    def test_adaptive_tool_budget_by_pressure(self):
        base = 16000
        self.assertEqual(adaptive_tool_char_budget(base, 0, 32000), base)
        self.assertEqual(adaptive_tool_char_budget(base, 8000, 32000), base)
        self.assertEqual(adaptive_tool_char_budget(base, 20000, 32000), int(base * 0.8))
        self.assertEqual(adaptive_tool_char_budget(base, 24000, 32000), int(base * 0.6))
        self.assertEqual(adaptive_tool_char_budget(base, 30000, 32000), int(base * 0.35))
        self.assertGreater(context_pressure(30000, 32000), 0.9)

    def test_agent_loop_emits_context_pruned(self):
        class FakeTools:
            root = "."
            permission = "read-only"
            calls = 0
            tool_cache_hits = 0
            tool_cache_misses = 0
            def specs(self):
                return []
            def call(self, name, args):
                self.calls += 1
                return {"ok": True, "output": "Z" * 6000}

        class FakeLLM:
            total_tokens = 0
            cache_hit_tokens = 0
            cache_miss_tokens = 0
            last_usage = {}
            def __init__(self):
                self.n = 0
            def chat(self, messages, **kwargs):
                self.n += 1
                self.last_usage = {"prompt_tokens": 28000}
                if self.n <= 3:
                    return {"content": "", "tool_calls": [{
                        "id": "c%d" % self.n, "type": "function",
                        "function": {"name": "read_file",
                                     "arguments": "{}"}}]}
                return {"content": "完成", "tool_calls": []}

        events = []
        ex = AutonomousPhaseExecutor(FakeLLM(), FakeTools(), "长上下文测试",
                                     events.append, max_tool_steps=4)
        ex.execute(SimpleNamespace(step_id="0"), SimpleNamespace(carry=[]))
        kinds = [e.get("type") for e in events]
        self.assertIn("context_pruned", kinds)
        self.assertIn("context_pressure", kinds)
        self.assertTrue(any(e.get("type") == "phase" and e.get("status") == "done"
                            and e.get("tool_context", {}).get("tool_messages") >= 1
                            and e.get("context", {}).get("prompt_tokens") == 28000
                            for e in events))


if __name__ == "__main__":
    unittest.main()
