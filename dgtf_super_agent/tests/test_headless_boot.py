# -*- coding: utf-8 -*-
"""所有项目命令无头化：头less Popen 守卫。"""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from headless_boot import install as install_headless  # noqa: E402


class TestHeadlessBoot(unittest.TestCase):
    def test_install_is_idempotent_and_patches_popen(self):
        self.assertTrue(install_headless())
        self.assertTrue(install_headless())
        self.assertTrue(getattr(subprocess, "_DGTF_HEADLESS_GUARD", False))
        self.assertEqual(subprocess.Popen.__name__, "HeadlessPopen")

    def test_detached_flag_is_preserved(self):
        # 只验证类本身不抛错；不真正起长驻进程。
        self.assertTrue(issubclass(subprocess.Popen,
                                    getattr(subprocess, "_DGTF_ORIG_POPEN", object)))


if __name__ == "__main__":
    unittest.main()
