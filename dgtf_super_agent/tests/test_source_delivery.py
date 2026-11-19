# -*- coding: utf-8 -*-
"""源码交付：worktree 写入 → 测试 → 提交 → 合并。"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from dgtf_super_agent.src.source_delivery import deliver


def _git(cwd, *args):
    return subprocess.run(["git"] + list(args), cwd=str(cwd),
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace")


class TestSourceDelivery(unittest.TestCase):
    def _repo(self):
        td = Path(tempfile.mkdtemp(prefix="sd_"))
        _git(td, "init", "-q")
        _git(td, "config", "user.email", "t@t.local")
        _git(td, "config", "user.name", "tester")
        _git(td, "config", "commit.gpgsign", "false")
        (td / ".gitignore").write_text(".autonomy_worktrees/\n", encoding="utf-8")
        (td / "README.md").write_text("x", encoding="utf-8")
        _git(td, "add", "-A")
        _git(td, "commit", "-qm", "init")
        return td

    def test_deliver_and_merge(self):
        td = self._repo()
        rel = "dgtf_super_agent/src/sd_demo.py"
        out = deliver(
            td, "demo delivery",
            [{"path": rel, "content": "VALUE = 42\n"}],
            test_commands=[[sys.executable, "-m", "py_compile", rel]],
            merge=True, confirm="DELIVER")
        self.assertTrue(out.get("ok"), out)
        self.assertTrue(out.get("merged"), out)
        self.assertEqual((td / rel).read_text(encoding="utf-8"), "VALUE = 42\n")
        self.assertTrue(out.get("commit_hash"))

    def test_reject_traversal_and_confirm(self):
        td = self._repo()
        out = deliver(td, "bad", [{"path": "../evil.py", "content": "x"}],
                      confirm="DELIVER")
        self.assertFalse(out.get("ok"))
        self.assertEqual(out.get("error"), "path_traversal")
        out2 = deliver(td, "bad", [{"path": "dgtf_super_agent/src/x.py",
                                    "content": "x"}], confirm="")
        self.assertFalse(out2.get("ok"))
        self.assertEqual(out2.get("error"), "confirm_required")


if __name__ == "__main__":
    unittest.main()
