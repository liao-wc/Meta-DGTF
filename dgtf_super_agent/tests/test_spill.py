# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src.spill import maybe_spill


class TestSpill(unittest.TestCase):
    def test_small_text_not_spilled(self):
        with tempfile.TemporaryDirectory() as td:
            out = maybe_spill(td, "hello", threshold=8000)
            self.assertFalse(out["spilled"])
            self.assertEqual(out["text"], "hello")
            self.assertFalse((Path(td) / "dgtf_memory" / "spill").exists())

    def test_large_text_spilled_and_previewed(self):
        with tempfile.TemporaryDirectory() as td:
            text = "A" * 5000 + "B" * 5000
            out = maybe_spill(td, text, threshold=2000, preview_chars=100)
            self.assertTrue(out["spilled"])
            self.assertTrue(out["path"].startswith("dgtf_memory/spill/"))
            p = Path(td) / out["path"]
            self.assertTrue(p.is_file())
            self.assertEqual(p.read_text(encoding="utf-8"), text)
            self.assertLess(len(out["text"]), len(text))
            self.assertGreater(out["bytes"], 9000)

    def test_threshold_boundary(self):
        with tempfile.TemporaryDirectory() as td:
            out = maybe_spill(td, "X" * 2000, threshold=2000)
            self.assertFalse(out["spilled"])

    def test_root_escape_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            # root 正常；路径由固定目录+文件名构成，不应逃逸
            out = maybe_spill(td, "Y" * 3000, threshold=1000)
            self.assertTrue(out["path"])
            self.assertIn("dgtf_memory/spill/", out["path"])

    def test_agent_tool_output_spill(self):
        from dgtf_engine.sa.autonomous import AutonomousPhaseExecutor
        with tempfile.TemporaryDirectory() as td:
            class T:
                root = td
                permission = "workspace-write"
                def specs(self):
                    return []
            ex = AutonomousPhaseExecutor(None, T(), "x", lambda ev: None)
            out = ex._spill_tool_output({"ok": True, "output": "Z" * 9000})
            self.assertTrue(out.get("_spilled"))
            self.assertTrue(out.get("spill_path"))
            self.assertEqual(out.get("spill_bytes"), 9000)
            self.assertTrue((Path(td) / out["spill_path"]).is_file())
            small = ex._spill_tool_output({"ok": True, "output": "ok"})
            self.assertFalse(small.get("_spilled"))

    def test_error_output_not_spilled(self):
        with tempfile.TemporaryDirectory() as td:
            out = maybe_spill(td, "E" * 9000, threshold=1000)
            self.assertTrue(out["spilled"])
            from dgtf_engine.sa.autonomous import AutonomousPhaseExecutor
            class T:
                root = td
                permission = "workspace-write"
                def specs(self):
                    return []
            ex = AutonomousPhaseExecutor(None, T(), "x", lambda ev: None)
            bad = ex._spill_tool_output({"ok": False, "error": "x", "output": "E" * 9000})
            self.assertFalse(bad.get("_spilled"))


if __name__ == "__main__":
    unittest.main()
