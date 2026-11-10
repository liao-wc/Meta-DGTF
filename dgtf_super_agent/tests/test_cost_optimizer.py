# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from dgtf_super_agent.src.cost_optimizer import CachingLLM, RunCache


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
