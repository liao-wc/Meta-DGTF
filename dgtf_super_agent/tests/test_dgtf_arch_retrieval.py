# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa.arch import retrieval


class TestRetrieval(unittest.TestCase):
    def test_modes(self):
        self.assertEqual(retrieval.layer_retrieval("你好", "auto")["items"], [])
        self.assertEqual(retrieval.layer_retrieval("检索一下", "off")["source"], "off")
        r = retrieval.layer_retrieval("检索一下", "off")
        self.assertEqual(r["items"], [])

    def test_workspace_context(self):
        root = Path(tempfile.mkdtemp())
        (root / "README.md").write_text("MARKER-README", encoding="utf-8")
        (root / "PROJECT_LAYOUT.md").write_text("LAYOUT-X", encoding="utf-8")
        (root / "notes.txt").write_text("n", encoding="utf-8")
        ctx = retrieval.workspace_context("查看项目目录结构", root)
        self.assertIn("MARKER-README", ctx)
        self.assertIn("LAYOUT-X", ctx)
        self.assertIn("notes.txt", ctx)
        self.assertEqual(retrieval.workspace_context("你好", root), "")

    def test_predicates(self):
        self.assertTrue(retrieval.is_workspace_task("列出根目录文件"))
        self.assertFalse(retrieval.is_workspace_task("你好"))
        self.assertTrue(retrieval.answer_grounded("这是 DGTF 引擎"))
        self.assertFalse(retrieval.answer_grounded(""))

    def test_cache_clear(self):
        retrieval.clear_cache()
        self.assertTrue(True)


if __name__ == "__main__":
    unittest.main()
