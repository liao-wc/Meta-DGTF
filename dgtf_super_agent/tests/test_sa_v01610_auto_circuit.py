# -*- coding: utf-8 -*-
"""SA V0.16.10 判据：dispatch 失败自动刷新熔断台账 + failing_backends 保留其他冷却。

覆盖：
  A：同一后端连续失败到 n≥4 后，dispatch 自己触发熔断写盘，下一次被 circuit_open 跳过；
  B：刷新熔断不抹掉其他后端既有冷却记录；
  C：failing_backends 单测：某后端恢复（成功率回升不再进 fail 名单）时，其旧冷却记录保留；
  D：版本 ≥ 0.16.10。
"""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa import backend_dispatch as bd


class _B:
    def __init__(self, name, ok=False, note="boom"):
        self.name = name
        self.kind = bd.KIND_CHAT
        self.cost = bd.COST_LOCAL
        self.quality = 4
        self.ok = ok
        self.note = note
        self.calls = 0

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx=None, emit=None):
        self.calls += 1
        return bd.BackendResult(self.ok, answer="ok" if self.ok else "",
                                note=self.note)


def _planned(*chain):
    return {"chain": list(chain), "reasons": [], "unavailable": []}


def _circuit(td):
    p = Path(td) / "dgtf_memory" / "sa_feedback" / "backend_circuit.json"
    if not p.is_file():
        return {}
    return (json.loads(p.read_text(encoding="utf-8")).get("backends") or {})


class TestAutoCircuit(unittest.TestCase):
    def setUp(self):
        bd.reset_negative_cache()

    def tearDown(self):
        bd.reset_negative_cache()

    def test_dispatch_failures_open_circuit_automatically(self):
        with tempfile.TemporaryDirectory() as td:
            stub = _B("local_llm", ok=False)
            reg = bd.BackendRegistry()
            reg.register(stub)
            for i in range(4):
                ctx = {"root": td, "ignore_negative_cache": True,
                       "ignore_circuit": True}
                out = bd.dispatch("你好", ctx, reg,
                                  planned=_planned("local_llm"))
                self.assertFalse(out["ok"])
                if i < 3:
                    self.assertNotIn("chat|local_llm", _circuit(td))
            rec = _circuit(td).get("chat|local_llm") or {}
            self.assertEqual(rec.get("state"), "open")

            out5 = bd.dispatch("你好",
                               {"root": td, "ignore_negative_cache": True},
                               reg, planned=_planned("local_llm"))
            self.assertEqual(out5["attempts"][0]["note"], "circuit_open")
            self.assertEqual(stub.calls, 4)

    def test_refresh_preserves_other_backend_circuit(self):
        with tempfile.TemporaryDirectory() as td:
            from dgtf_engine.sa.arch.action_runtime import ActionStats
            st = ActionStats(td)
            for _ in range(5):
                st.record("backend", "other", False, 1000)
            from dgtf_engine.sa.arch.action_runtime import failing_backends
            opened = failing_backends(td, min_n=4, max_success=0.35,
                                      task_cls="chat")
            self.assertIn("other", opened)

            stub = _B("local_llm", ok=False)
            reg = bd.BackendRegistry()
            reg.register(stub)
            for _ in range(4):
                bd.dispatch("你好",
                            {"root": td, "ignore_negative_cache": True,
                             "ignore_circuit": True},
                            reg, planned=_planned("local_llm"))
            books = _circuit(td)
            self.assertEqual((books.get("chat|local_llm") or {}).get("state"),
                             "open")
            self.assertEqual((books.get("chat|other") or {}).get("state"),
                             "open")

    def test_failing_backends_keeps_recovered_old_record(self):
        with tempfile.TemporaryDirectory() as td:
            from dgtf_engine.sa.arch.action_runtime import (
                ActionStats, failing_backends)
            st = ActionStats(td)
            for _ in range(5):
                st.record("backend_class", "bad1|chat", False, 1000)
            first = failing_backends(td, min_n=4, max_success=0.4,
                                     task_cls="chat")
            self.assertIn("bad1", first)
            # bad1 恢复成功率 → 不再进 fail 名单
            for _ in range(20):
                st.record("backend_class", "bad1|chat", True, 100)
            for _ in range(5):
                st.record("backend_class", "bad2|chat", False, 1000)
            second = failing_backends(td, min_n=4, max_success=0.4,
                                      task_cls="chat")
            self.assertIn("bad2", second)
            self.assertNotIn("bad1", second)
            books = _circuit(td)
            self.assertIn("chat|bad2", books)
            self.assertIn("chat|bad1", books,
                          "未进入本次 fail 名单的既有冷却记录应保留")


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 10))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
