# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa.agent_instructions import (
    discover, load, merge, summary)


class TestAgentInstructions(unittest.TestCase):
    def test_load_and_merge(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "AGENTS.md").write_text("项目规则 A", encoding="utf-8")
            (root / ".agents").mkdir()
            (root / ".agents" / "AGENTS.md").write_text("更具体 B", encoding="utf-8")
            files = discover(root)
            self.assertEqual(len(files), 2)
            out = load(root)
            self.assertIn("项目规则 A", out["text"])
            self.assertIn("更具体 B", out["text"])
            self.assertFalse(out["truncated"])
            merged = merge("用户指令", root)
            self.assertTrue(merged.startswith("用户指令"))
            self.assertIn("项目指令（自动加载）", merged)
            self.assertIn("项目规则 A", merged)

    def test_cap(self):
        with tempfile.TemporaryDirectory() as td:
            Path(td, "AGENTS.md").write_text("X" * 5000, encoding="utf-8")
            out = load(td, max_bytes=200)
            self.assertTrue(out["truncated"])
            self.assertLessEqual(len(out["text"]), 500)
            self.assertTrue(summary(td, max_bytes=200)["truncated"])

    def test_no_file(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(merge("", td), "")
            self.assertEqual(load(td)["text"], "")
            self.assertEqual(summary(td)["files"], [])

    def test_ignores_outside_root(self):
        with tempfile.TemporaryDirectory() as td:
            # 候选路径固定，不会因为 root 外存在同名文件被读到
            self.assertEqual(discover(td), [])


if __name__ == "__main__":
    unittest.main()
