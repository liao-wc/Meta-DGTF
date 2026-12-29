# -*- coding: utf-8 -*-
"""SA V0.15.7 判据：browser-mcp 版本自适应，恢复网页版后端。

覆盖：
  A：mcp_exe() 从多版本安装目录选最新；env 覆盖优先；缺失回落固定路径；
  B：deepseek_web / workbuddy_web 的 available() 不再因旧钉死路径误判；
  C：版本号 0.15.7。
"""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import deepseek_web_backend as dw
from dgtf_engine.sa import workbuddy_web_backend as ww


class TestMcpDiscovery(unittest.TestCase):
    def _layout(self, root: Path, versions):
        for v in versions:
            p = root / v / "bin" / "browser-mcp.exe"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("stub", encoding="utf-8")

    def test_picks_latest_semver(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._layout(root, ("1.2.1", "1.3.0", "1.3.2", "1.3.1"))
            pinned = root / "1.2.1" / "bin" / "browser-mcp.exe"
            with mock.patch.object(dw, "MCP_REL", str(pinned)), \
                 mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("DGTF_BROWSER_MCP_EXE", None)
                got = dw.mcp_exe()
            self.assertEqual(got, root / "1.3.2" / "bin" / "browser-mcp.exe")

    def test_env_override_wins(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            self._layout(root, ("1.2.1", "1.3.2"))
            custom = root / "custom.exe"
            custom.write_text("stub", encoding="utf-8")
            pinned = root / "1.2.1" / "bin" / "browser-mcp.exe"
            with mock.patch.object(dw, "MCP_REL", str(pinned)), \
                 mock.patch.dict(os.environ, {"DGTF_BROWSER_MCP_EXE": str(custom)}):
                self.assertEqual(dw.mcp_exe(), custom)

    def test_fallback_when_no_versions_installed(self):
        with tempfile.TemporaryDirectory() as td:
            pinned = Path(td) / "1.2.1" / "bin" / "browser-mcp.exe"
            with mock.patch.object(dw, "MCP_REL", str(pinned)), \
                 mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("DGTF_BROWSER_MCP_EXE", None)
                self.assertEqual(dw.mcp_exe(), pinned)

    def test_web_backends_available(self):
        with mock.patch.object(dw, "mcp_exe", return_value=Path(__file__)):
            ok, why = dw.DeepSeekWebBackend().available({})
            self.assertTrue(ok, why)
            ok2, why2 = ww.WorkBuddyWebBackend().available({})
            self.assertTrue(ok2, why2)
        self.assertFalse(ww.WorkBuddyWebBackend().available(
            {"allow_workbuddy_web": False})[0])


class TestVersion(unittest.TestCase):
    def test_semver(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(tuple(int(x) for x in SEMVER.split(".")), (0, 15, 7))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
