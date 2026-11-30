# -*- coding: utf-8 -*-
"""executor_port 只读权限门禁。"""
from __future__ import annotations

import tempfile
from pathlib import Path
import unittest

from dgtf_super_agent.src import executor_port


class TestExecutorPermission(unittest.TestCase):
    def test_read_only_blocks_write(self):
        with tempfile.TemporaryDirectory() as td:
            ok, note = executor_port.apply_action(
                td, {"op": "write_file", "path": "tmp/x.txt", "content": "x"},
                permission="read-only")
        self.assertFalse(ok)
        self.assertIn("read_only", note)

    def test_read_only_allows_safe_run_cmd(self):
        # 纯只读命令（版本查询）允许在 read-only 下执行。
        with tempfile.TemporaryDirectory() as td:
            ok, note = executor_port.apply_action(
                td, {"op": "run_cmd", "cmd": "python --version"},
                permission="read-only")
        self.assertTrue(ok, note)

    def test_read_only_blocks_mutating_run_cmd(self):
        # py_compile 会写 __pycache__，必须被 read-only 拒绝。
        with tempfile.TemporaryDirectory() as td:
            ok, note = executor_port.apply_action(
                td, {"op": "run_cmd",
                     "cmd": "python -m py_compile dgtf_app/server.py"},
                permission="read-only")
        self.assertFalse(ok)
        self.assertIn("read_only", note)

    def test_workspace_write_allows_mkdir(self):
        with tempfile.TemporaryDirectory() as td:
            ok, note = executor_port.apply_action(
                td, {"op": "mkdir", "path": "tmp/d"},
                permission="workspace-write")
        self.assertTrue(ok, note)

    def test_delete_and_restore_trash(self):
        with tempfile.TemporaryDirectory() as td:
            ok, _ = executor_port.apply_action(
                td, {"op": "write_file", "path": "tmp/a.txt",
                     "content": "hello"})
            self.assertTrue(ok)
            ok, note = executor_port.apply_action(
                td, {"op": "delete_file", "path": "tmp/a.txt"})
            self.assertTrue(ok, note)
            ok, note = executor_port.restore_trash(td, "a.txt")
            self.assertTrue(ok, note)
            self.assertEqual(
                (Path(td) / "tmp" / "a.txt").read_text(encoding="utf-8"),
                "hello")


if __name__ == "__main__":
    unittest.main()
