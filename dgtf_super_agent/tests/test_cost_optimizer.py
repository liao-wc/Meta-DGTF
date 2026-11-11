# -*- coding: utf-8 -*-
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from dgtf_super_agent.src.cost_optimizer import CachingLLM, RunCache, normalize_task, compress_messages, workspace_fingerprint


class Fake:
    model = "fake"
    def __init__(self): self.calls = 0
    def chat(self, messages, **kwargs):
        self.calls += 1
        return SimpleNamespace(content="cached", tool_calls=[])


class TestCostOptimizer(unittest.TestCase):
    def test_cache_hit(self):
        f = Fake(); c = CachingLLM(f, cache_dir=Path(tempfile.mkdtemp()))
        a = c.chat([{"role": "user", "content": "hello"}])
        b = c.chat([{"role": "user", "content": "hello"}])
        self.assertEqual(a.content, "cached")
        self.assertEqual(b.content, "cached")
        self.assertEqual(f.calls, 1)
        self.assertEqual(c.stats()["hits"], 1)
        self.assertEqual(c.stats()["calls"], 1)

    def test_run_cache(self):
        c = RunCache(Path(tempfile.mkdtemp()) / "runs.json")
        self.assertIsNone(c.get("t", ".", "m", "v"))
        c.put("t", ".", "m", {"run_id": "r1", "status": "done"}, "v")
        self.assertEqual(c.get("t", ".", "m", "v")["run_id"], "r1")
        self.assertEqual(normalize_task("请帮我 1+1？"), "11")
        self.assertEqual(c.get("请帮我 t？", ".", "m", "v")["run_id"], "r1")
        long_msgs = compress_messages([{"role": "user", "content": "x" * 20000}], 1000)
        self.assertLess(len(long_msgs[0]["content"]), 1200)
        self.assertTrue(long_msgs[0]["content"].endswith("[compressed]"))
        d = Path(tempfile.mkdtemp())
        f1 = workspace_fingerprint(d)
        (d / "a.txt").write_text("x", encoding="utf-8")
        f2 = workspace_fingerprint(d)
        self.assertNotEqual(f1, f2)
        nested = d / "docs"
        nested.mkdir()
        (nested / "a.md").write_text("deep", encoding="utf-8")
        f3 = workspace_fingerprint(d)
        self.assertNotEqual(f2, f3)

class TestRouteLocalFirst(unittest.TestCase):
    def test_prefer_remote_is_cost_aware(self):
        from dgtf_super_agent.src import route_kernel as rk
        self.assertFalse(rk._prefer_remote("你好"))
        self.assertTrue(rk._prefer_remote("请分析这份财报的风险"))
        self.assertFalse(rk._prefer_remote("普通长文本" * 40))

    def test_force_local_env(self):
        from unittest import mock
        from dgtf_super_agent.src import route_kernel as rk
        with mock.patch.dict("os.environ", {"DGTF_FORCE_LOCAL": "1"}):
            self.assertFalse(rk._prefer_remote("请分析这份财报的风险"))

    def test_answer_cache_stats(self):
        from dgtf_super_agent.src import route_kernel as rk
        key = "test-provider|test-model|8|缓存命中测试"
        before = rk.answer_cache_stats()["hit"]
        rk._answer_cache_put(key, {"answer": "ok"})
        got = rk._answer_cache_get(key)
        self.assertEqual(got["answer"], "ok")
        self.assertEqual(rk.answer_cache_stats()["hit"], before + 1)

class TestRunCachePersistent(unittest.TestCase):
    def test_stats_redaction_and_clear(self):
        from dgtf_super_agent.src.cost_optimizer import RunCache
        path = Path(tempfile.mkdtemp()) / "run_results.json"
        rc = RunCache(path=path, ttl_seconds=3600)
        self.assertIsNone(rc.get("task", ".", "model", "v1", "fp"))
        self.assertEqual(rc.stats()["misses"], 1)
        rc.put("task", ".", "model",
               {"answer": "sk-1234567890abcdef", "api_key": "secret",
                "nested": {"token": "abc"}}, "v1", "fp")
        hit = rc.get("task", ".", "model", "v1", "fp")
        self.assertEqual(hit["api_key"], "***redacted***")
        self.assertEqual(hit["nested"]["token"], "***redacted***")
        self.assertNotIn("sk-1234567890abcdef", hit["answer"])
        self.assertEqual(rc.stats()["hits"], 1)
        self.assertEqual(rc.stats()["writes"], 1)
        # 工作区指纹变化后，同一个任务不得命中旧缓存
        self.assertIsNone(rc.get("task", ".", "model", "v1", "fp-changed"))
        rc.clear()
        self.assertIsNone(rc.get("task", ".", "model", "v1", "fp"))
        self.assertEqual(rc.stats()["hits"], 0)

class TestCacheCorrectness(unittest.TestCase):
    def test_memory_fingerprint_changes(self):
        from dgtf_super_agent.src.cost_optimizer import memory_fingerprint
        root = Path(tempfile.mkdtemp())
        a = memory_fingerprint(root)
        path = root / "runs" / "v2main"
        path.mkdir(parents=True)
        (path / "global_memory.json").write_text('{"items": []}', encoding="utf-8")
        b = memory_fingerprint(root)
        self.assertNotEqual(a, b)

    def test_time_sensitive_bypass(self):
        from dgtf_super_agent.src import route_kernel as rk
        self.assertTrue(rk._is_time_sensitive("今天最新价格是多少"))
        self.assertFalse(rk._is_time_sensitive("解释一下这个概念"))
        self.assertTrue(rk._ANSWER_PROMPT_VERSION.startswith("answer-v3"))

    def test_remote_daily_budget(self):
        import os
        from unittest import mock
        from dgtf_super_agent.src import llm as llm_mod
        payload = {"choices": [{"message": {"content": "ok"}}],
                   "usage": {"total_tokens": 1}}
        class R:
            def read(self): return json.dumps(payload).encode()
            def __enter__(self): return self
            def __exit__(self, *a): return False
        old = dict(llm_mod._BUDGET_STATE)
        try:
            llm_mod._BUDGET_STATE.update({"day": "", "remote": 0, "total": 0})
            ledger = (Path(tempfile.mkdtemp()) / "dgtf_memory"
                      / "cache" / "llm_budget.json")
            with mock.patch.dict(os.environ, {
                    "DEEPSEEK_API_KEY": "test-key",
                    "DGTF_REMOTE_DAILY_LIMIT": "1",
                    "DGTF_BUDGET_PERSIST": "1",
                    "DGTF_BUDGET_LEDGER": str(ledger)}), \
                    mock.patch("urllib.request.urlopen", return_value=R()):
                c = llm_mod.OpenAICompatibleClient(
                    base_url="https://api.deepseek.com/v1")
                c.chat([{"role": "user", "content": "x"}])
                with self.assertRaises(RuntimeError):
                    c.chat([{"role": "user", "content": "y"}])
                self.assertTrue(ledger.exists())
        finally:
            llm_mod._BUDGET_STATE.clear()
            llm_mod._BUDGET_STATE.update(old)

class TestToolCache(unittest.TestCase):
    def test_read_file_cache_and_invalidation(self):
        from dgtf_super_agent.src.autonomous import WorkspaceTools
        root = Path(tempfile.mkdtemp())
        (root / "a.txt").write_text("hello", encoding="utf-8")
        tools = WorkspaceTools(root, permission="workspace-write")
        a = tools.call("read_file", {"path": "a.txt"})
        b = tools.call("read_file", {"path": "a.txt"})
        self.assertEqual(a["output"], "hello")
        self.assertEqual(b["output"], "hello")
        self.assertEqual(tools.calls, 1)
        self.assertEqual(tools.tool_cache_hits, 1)
        tools.call("write_file", {"path": "b.txt", "content": "x"})
        tools.call("read_file", {"path": "a.txt"})
        self.assertEqual(tools.calls, 3)

class TestCostDashboard(unittest.TestCase):
    def test_usage_ledger_aggregate(self):
        import os
        from unittest import mock
        from dgtf_super_agent.src.cost_dashboard import record_usage, dashboard
        d = Path(tempfile.mkdtemp())
        with mock.patch.dict(os.environ, {
                "DGTF_USAGE_DIR": str(d),
                "DGTF_USAGE_LOG": "1",
                "DGTF_PRICE_CACHE_HIT_PER_M": "0.5",
                "DGTF_PRICE_INPUT_PER_M": "2",
                "DGTF_PRICE_OUTPUT_PER_M": "8"}):
            record_usage("deepseek-chat", {
                "prompt_tokens": 1000, "completion_tokens": 100,
                "total_tokens": 1100,
                "prompt_cache_hit_tokens": 800,
                "prompt_cache_miss_tokens": 200}, remote=True, root=d)
            record_usage("deepseek-chat", {
                "prompt_tokens": 500, "completion_tokens": 50,
                "total_tokens": 550,
                "prompt_cache_hit_tokens": 0,
                "prompt_cache_miss_tokens": 500}, remote=True, root=d)
            out = dashboard(root=d)
        self.assertEqual(out["calls"], 2)
        self.assertEqual(out["remote_calls"], 2)
        self.assertEqual(out["total_tokens"], 1650)
        self.assertEqual(out["cache_hit_tokens"], 800)
        self.assertEqual(out["cache_miss_tokens"], 700)
        self.assertAlmostEqual(out["cache_hit_rate"], 0.5333, places=3)
        self.assertIsNotNone(out["estimated_cost"])
        lines = (d / (out["day"] + ".jsonl")).read_text(encoding="utf-8")
        self.assertNotIn("content", lines)
        self.assertNotIn("messages", lines)

class TestOfficialPricing(unittest.TestCase):
    def test_deepseek_official_peak_and_idle(self):
        import os
        from datetime import datetime, timedelta, timezone
        from unittest import mock
        from dgtf_super_agent.src.cost_dashboard import dashboard
        d = Path(tempfile.mkdtemp())
        day = "2026-11-09"
        tz = timezone(timedelta(hours=8))
        peak_ts = int(datetime(2026, 11, 9, 10, 0, tzinfo=tz).timestamp())
        idle_ts = int(datetime(2026, 11, 14, 10, 0, tzinfo=tz).timestamp())
        rows = [
            {"ts": peak_ts, "day": day, "model": "deepseek-flash", "remote": True,
             "prompt_tokens": 2000000, "completion_tokens": 1000000,
             "total_tokens": 3000000,
             "cache_hit_tokens": 1000000, "cache_miss_tokens": 1000000},
            {"ts": idle_ts, "day": day, "model": "deepseek-flash", "remote": True,
             "prompt_tokens": 2000000, "completion_tokens": 1000000,
             "total_tokens": 3000000,
             "cache_hit_tokens": 1000000, "cache_miss_tokens": 1000000},
        ]
        (d / (day + ".jsonl")).write_text(
            "\n".join(json.dumps(r) for r in rows), encoding="utf-8")
        with mock.patch.dict(os.environ, {
                "DGTF_USAGE_DIR": str(d),
                "DGTF_PRICE_MODE": "official",
                "DGTF_PEAK_MODE": "auto"}):
            out = dashboard(root=d, day=day)
        # peak: 1M*0.04 + 1M*2 + 1M*8 = 10.04
        # idle: 1M*0.02 + 1M*1 + 1M*4 = 5.02
        self.assertAlmostEqual(out["estimated_cost"], 15.06, places=2)
        self.assertEqual(out["pricing_source"], "deepseek-official-2026-11")

class TestSessionAttribution(unittest.TestCase):
    def test_current_vs_global(self):
        import os
        from unittest import mock
        from dgtf_super_agent.src.cost_dashboard import record_usage, dashboard
        root = Path(tempfile.mkdtemp())
        mem = root / "dgtf_memory"
        mem.mkdir()
        (mem / "dsh_current_pin.json").write_text(
            json.dumps({"session_id": "session-test-1"}), encoding="utf-8")
        (mem / "dsh_active_conversation.json").write_text(
            json.dumps({"conversation_id": "conv-test-1"}), encoding="utf-8")
        with mock.patch.dict(os.environ, {
                "DGTF_USAGE_DIR": str(mem / "cache" / "llm_usage"),
                "DGTF_USAGE_LOG": "1",
                "DGTF_LLM_SESSION_ID": ""}), \
                mock.patch("dgtf_super_agent.src.cost_dashboard._CURRENT_IDS_CACHE", {}):
            record_usage("deepseek-flash", {
                "prompt_tokens": 10, "completion_tokens": 2,
                "total_tokens": 12, "prompt_cache_hit_tokens": 6,
                "prompt_cache_miss_tokens": 4}, remote=True, root=root)
            one = dashboard(root=root, session_id="session-test-1")
            two = dashboard(root=root, session_id="session-other")
        self.assertEqual(one["calls"], 1)
        self.assertEqual(one["current"]["calls"], 1)
        self.assertEqual(one["current"]["cache_hit_tokens"], 6)
        self.assertEqual(two["calls"], 1)
        self.assertEqual(two["current"]["calls"], 0)
        self.assertEqual(one["current_conversation_id"], "conv-test-1")







