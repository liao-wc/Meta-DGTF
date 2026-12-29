# -*- coding: utf-8 -*-
"""SA V0.15.8 判据：搜索/上下文/内核回退残余旧路径终清。

覆盖：
  A：chat_actions 代码搜索优先扫 dgtf_engine/sa；
  B：tool_broker.collect 真实采集 dgtf_engine/sa 下模块；
  C：arch.kernel._port_root 指向当前 v2_port，回退不再指旧 src；
  D：版本号 0.15.8。
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa import chat_actions
from dgtf_engine.sa.arch import kernel
from dgtf_engine.sa.native import tool_broker


class TestResidualPaths(unittest.TestCase):
    def test_chat_actions_search_uses_new_sa_path(self):
        src = Path(chat_actions.__file__).read_text(encoding="utf-8")
        self.assertIn("'path': 'dgtf_engine/sa',", src)
        self.assertNotIn("'path': 'dgtf_super_agent/src',", src)

    def test_tool_broker_collects_sa_engine_module(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "docs").mkdir()
            p = root / "dgtf_engine" / "sa" / "local_llm_backend.py"
            p.parent.mkdir(parents=True)
            p.write_text("local_llm_backend 8080 后端", encoding="utf-8")
            rows = tool_broker.collect("local_llm_backend", root, max_items=3)
            self.assertTrue(any("local_llm_backend.py" in str(r) for r in rows),
                            str(rows)[:300])

    def test_kernel_port_root_current(self):
        p = kernel._port_root()
        self.assertTrue(p.is_dir(), str(p))
        self.assertEqual(p.name, "v2_port")
        self.assertEqual(p.parent.name, "sa")
        src = Path(kernel.__file__).read_text(encoding="utf-8")
        self.assertNotIn('"dgtf_super_agent" / "src" / "dgtf_v2_port"', src)


class TestVersion(unittest.TestCase):
    def test_semver(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(tuple(int(x) for x in SEMVER.split(".")), (0, 15, 8))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
