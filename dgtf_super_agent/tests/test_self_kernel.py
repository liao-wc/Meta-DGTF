# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dgtf_super_agent.src import self_kernel as sk
from dgtf_engine.sa import xiaosa as xk


class TestSelfKernel(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        # self_kernel 是 xiaosa 的兼容 shim；路径状态在 xiaosa 模块里。
        self._orig = (xk.SELF_DIR, xk.STATE_PATH, xk.JOURNAL_PATH, xk.AUTONOMY_DIR)
        xk.SELF_DIR = self.td / "self"
        xk.STATE_PATH = xk.SELF_DIR / "state.json"
        xk.JOURNAL_PATH = xk.SELF_DIR / "journal.jsonl"
        xk.AUTONOMY_DIR = self.td / "autonomy"

    def tearDown(self):
        (xk.SELF_DIR, xk.STATE_PATH, xk.JOURNAL_PATH, xk.AUTONOMY_DIR) = self._orig

    def test_initial_state_and_revision(self):
        d = sk.load_state()
        self.assertEqual(d["schema"], "meta_dgtf.self.v1")
        d2 = sk.save_state(d)
        self.assertGreater(d2["revision"], d["revision"])
        self.assertTrue(sk.STATE_PATH.is_file())

    def test_reflect_idempotent_and_journal(self):
        run = {"id": "r1", "task": "demo", "status": "done", "final": "ok"}
        a = sk.reflect_run(run)
        b = sk.reflect_run(run)
        self.assertTrue(a.get("ok"))
        self.assertTrue(b.get("idempotent"))
        rows = sk.journal(10)
        self.assertEqual(len([x for x in rows if x.get("type") == "reflection"]), 1)
        st = sk.load_state()
        self.assertEqual(st["stats"]["runs"], 1)

    def test_introspection_honest(self):
        q = sk.answer_query("你是谁")
        self.assertTrue(q.get("handled"))
        self.assertIn("功能性自我模型", q.get("answer"))
        q = sk.answer_query("你有意识吗")
        self.assertTrue(q.get("handled"))
        self.assertIn("没有证据", q.get("answer"))
        q = sk.answer_query("完全无关的第三方问题")
        self.assertFalse(q.get("handled"))

    def test_capabilities_and_unknown_skill(self):
        caps = sk.capabilities()
        self.assertGreater(len(caps), 5)
        self.assertTrue(any(c.get("id") == "shell" for c in caps))


if __name__ == "__main__":
    unittest.main()
