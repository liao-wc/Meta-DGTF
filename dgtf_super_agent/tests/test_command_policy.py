# -*- coding: utf-8 -*-
"""统一命令策略测试。"""
from __future__ import annotations

import tempfile
import unittest

from dgtf_engine.sa.arch.command_policy import execute


class TestCommandPolicy(unittest.TestCase):
    def test_whitelist_dry_run(self):
        with tempfile.TemporaryDirectory() as td:
            r = execute("python --version", root=td)
        self.assertTrue(r.get("ok"))
        self.assertEqual(r.get("mode"), "whitelist")
        self.assertTrue(r.get("dry_run"))

    def test_whitelist_execute(self):
        with tempfile.TemporaryDirectory() as td:
            r = execute("python --version", root=td, execute_it=True)
        self.assertTrue(r.get("ok"), r)
        self.assertTrue(r.get("executed"))

    def test_sandbox_stdin(self):
        with tempfile.TemporaryDirectory() as td:
            r = execute('python -c "import sys;print(sys.stdin.read().strip())"',
                        root=td, mode="sandbox", execute_it=True,
                        stdin="hello")
        self.assertTrue(r.get("ok"), r)
        self.assertIn("hello", r.get("stdout") or "")

    def test_risk_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            r = execute("rm -rf /", root=td, mode="sandbox",
                        execute_it=True)
        self.assertTrue(r.get("blocked"), r)


if __name__ == "__main__":
    unittest.main()
