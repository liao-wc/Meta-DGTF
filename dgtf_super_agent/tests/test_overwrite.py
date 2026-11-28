# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path
from dgtf_super_agent.src.dgtf_arch import action_governor as ag


class TestOverwrite(unittest.TestCase):
    def test_full_access_workspace_overwrite(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "tmp" / "ow.txt"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("old", encoding="utf-8")
            r = ag.handle("创建文件 tmp/ow.txt，内容为 new",
                          {"root": td, "permission": "danger-full-access",
                           "session_id": "test"})
            self.assertTrue(r and r.get("ok"), r)
            self.assertEqual(p.read_text(encoding="utf-8"), "new")

    def test_workspace_write_existing_needs_approval(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "tmp" / "ow2.txt"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("old", encoding="utf-8")
            r = ag.handle("创建文件 tmp/ow2.txt，内容为 new",
                          {"root": td, "permission": "workspace-write",
                           "session_id": "test2"})
            self.assertEqual((r or {}).get("stop_reason"), "approval_required")
            self.assertEqual(p.read_text(encoding="utf-8"), "old")


if __name__ == "__main__":
    unittest.main()