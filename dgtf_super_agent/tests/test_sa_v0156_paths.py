# -*- coding: utf-8 -*-
"""SA V0.15.6 判据：SA 源码交付/规划/路径解析覆盖 dgtf_engine/sa/。

覆盖：
  A：source_delivery 允许向当前 SA 源码树交付，越界仍拒；
  B：sa_core 规划读/校验允许当前 SA 源码树，越界仍拒；
  C：agent_loop 裸文件名可解析到当前 SA 模块；
  D：版本号 0.15.6。
"""
from __future__ import annotations

import os
import unittest
from pathlib import Path

from dgtf_engine.sa import agent_loop, sa_core, source_delivery


class TestSAEngineSourceAllowed(unittest.TestCase):
    def test_source_delivery_allows_sa_engine(self):
        ok, norm = source_delivery._safe_rel("dgtf_engine/sa/local_llm_backend.py")
        self.assertTrue(ok, norm)
        self.assertEqual(norm, "dgtf_engine/sa/local_llm_backend.py")
        self.assertFalse(source_delivery._safe_rel(
            "dgtf_engine/sa/../../dgtf_config.yaml")[0])
        self.assertFalse(source_delivery._safe_rel("dgtf_engine/sa/x.exe")[0])

    def test_plan_read_allows_sa_engine(self):
        self.assertIn("dgtf_engine/sa/", sa_core._PLAN_READ_PREFIX)
        steps = [
            {"op": "read", "path": "dgtf_engine/sa/local_llm_backend.py"},
            {"op": "verify", "path": "dgtf_engine/sa/backend_dispatch.py",
             "expect_contains": "local_llm"},
        ]
        self.assertEqual(sa_core._validate_plan_steps(steps), [],
                         str(sa_core._validate_plan_steps(steps)))
        bad = [
            {"op": "read", "path": "dgtf_engine/sa/../../dgtf_config.yaml"},
            {"op": "read", "path": "dgtf_engine/sa/backend_dispatch.py"},
        ]
        errs = sa_core._validate_plan_steps(bad)
        self.assertTrue(any("step_1_path" in e for e in errs), errs)

    def test_agent_loop_resolves_bare_sa_module(self):
        p = agent_loop._resolve_repo_path("local_llm_backend.py")
        self.assertIsNotNone(p)
        self.assertTrue(Path(p).is_file())
        self.assertIn("dgtf_engine" + os.sep + "sa", str(p))


class TestVersion(unittest.TestCase):
    def test_semver(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(tuple(int(x) for x in SEMVER.split(".")), (0, 15, 6))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
