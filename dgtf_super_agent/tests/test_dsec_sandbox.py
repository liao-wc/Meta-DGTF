# -*- coding: utf-8 -*-
"""DSec-lite 沙箱测试。"""
from __future__ import annotations

import tempfile
import unittest

from dgtf_engine.sa.arch.dsec_sandbox import run


class TestDSecSandbox(unittest.TestCase):
    def test_stdin_and_output(self):
        with tempfile.TemporaryDirectory() as td:
            r = run('python -c "import sys;print(sys.stdin.read().strip())"',
                    root=td, input_text="hello", timeout_s=10)
        self.assertTrue(r.get("ok"), r)
        self.assertIn("hello", r.get("stdout") or "")

    def test_timeout(self):
        with tempfile.TemporaryDirectory() as td:
            r = run('python -c "import time;time.sleep(5)"', root=td,
                    timeout_s=0.3)
        self.assertTrue(r.get("timed_out"), r)

    def test_risk_blocked(self):
        with tempfile.TemporaryDirectory() as td:
            r = run("rm -rf /", root=td)
        self.assertTrue(r.get("blocked"), r)

    def test_audit_written(self):
        with tempfile.TemporaryDirectory() as td:
            r = run('python -c "print(1)"', root=td)
            audit = __import__("pathlib").Path(td) / "dgtf_memory" / "dsec_sandbox" / "audit.jsonl"
            exists = audit.is_file()
        self.assertTrue(r.get("ok"), r)
        self.assertTrue(exists)
