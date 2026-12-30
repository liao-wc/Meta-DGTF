# -*- coding: utf-8 -*-
"""SA V0.16.30 判据：自指 Why 只接受自指句式，不截走外部故障排查问句。

覆盖：
  A：自指“你为什么这样做/为什么刚才/你的理由”仍走 kind=why，并引用 journal；
  B：“这个报错的原因是什么/失败的理由/why Does the parser error”不再走 why
     （原裸 原因|理由|why 会误截）；未命中时为 handled=False 或其它非 why 类型；
  C：版本 ≥ 0.16.30。
"""
from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path

from dgtf_engine.sa import xiaosa as xs


class TestWhyScope(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self._orig = (xs.ROOT, xs.SELF_DIR, xs.STATE_PATH, xs.JOURNAL_PATH,
                      xs.AUTONOMY_DIR, xs.MAX_JOURNAL)
        xs.ROOT = self.td
        xs.SELF_DIR = self.td / "dgtf_memory" / "self"
        xs.STATE_PATH = xs.SELF_DIR / "state.json"
        xs.JOURNAL_PATH = xs.SELF_DIR / "journal.jsonl"
        xs.AUTONOMY_DIR = self.td / "dgtf_memory" / "autonomy"
        xs.MAX_JOURNAL = 5000
        (self.td / "dgtf_app").mkdir(parents=True, exist_ok=True)
        (self.td / "dgtf_app" / "server.py").write_text(
            'APP_VERSION = "9.9.9"\n', encoding="utf-8")
        st = xs._default_state()
        st["identity"]["version"] = "9.9.9"
        xs.save_state(st)
        xs.append_journal({"type": "reflection", "task": "demo",
                           "summary": "demojournal"})

    def tearDown(self):
        (xs.ROOT, xs.SELF_DIR, xs.STATE_PATH, xs.JOURNAL_PATH,
         xs.AUTONOMY_DIR, xs.MAX_JOURNAL) = self._orig

    def test_self_why_still_answers_with_journal(self):
        r = xs.answer_query("你为什么这样做")
        self.assertTrue(r.get("handled"))
        self.assertEqual(r.get("kind"), "why")
        self.assertIn("demojournal", str(r.get("answer") or ""))
        r2 = xs.answer_query("你的理由是什么")
        self.assertEqual(r2.get("kind"), "why")

    def test_external_troubleshooting_not_hijacked(self):
        for q in ("这个报错的原因是什么",
                  "接口失败的理由可能是什么",
                  "why does the parser error happen"):
            with self.subTest(q=q):
                r = xs.answer_query(q)
                self.assertNotEqual(r.get("kind"), "why",
                                    "外部故障排查不应被自指 why 截走")

    def test_external_with_self_pronoun_still_not_why_when_error(self):
        r = xs.answer_query("你的代码报错的原因是什么")
        self.assertNotEqual(r.get("kind"), "why")


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 30))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
