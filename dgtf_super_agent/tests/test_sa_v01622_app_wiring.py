# -*- coding: utf-8 -*-
"""SA V0.16.22 判据：App 2.16.665 的 SA 诊断/控制面接线与小SA 写入口 CSRF。

覆盖（静态契约 + 版本）：
  A：GET /api/sa/backends/health 已接入 sa_health_report，传 task_class 与 registry；
  B：POST /api/sa/backends/circuit/reset 走 _guard(mutate=True)、透传 task_cls；
  C：9 个 /api/self/* 写入口统一 _guard(mutate=True)，不再有裸 _guard()；
     前端 api() 仍统一带 X-CSRF-Token（不破坏同源面板）；
  D：APP_VERSION ≥ 2.16.665 且有对应发布说明；SA 版本 ≥ 0.16.22。
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SERVER = ROOT / "dgtf_app" / "server.py"
APP_JS = ROOT / "dgtf_app" / "static" / "app.js"


class TestServerWiring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = SERVER.read_text(encoding="utf-8")

    def test_health_route(self):
        self.assertIn('if p == "/api/sa/backends/health":', self.src)
        self.assertIn("sa_health_report as _shr", self.src)
        i = self.src.index('if p == "/api/sa/backends/health":')
        seg = self.src[i:i + 1600]
        self.assertIn("task_cls=_hcls", seg)
        self.assertIn("registry=_brh({})", seg)
        self.assertIn("build_registry as _brh", seg)

    def test_reset_route_guard_and_task_cls(self):
        self.assertIn('if p == "/api/sa/backends/circuit/reset":', self.src)
        i = self.src.index('if p == "/api/sa/backends/circuit/reset":')
        seg = self.src[i:i + 900]
        self.assertIn("if not self._guard(mutate=True):", seg)
        self.assertIn("task_cls=_rtc", seg)
        self.assertIn("task_cls", seg)

    def test_self_write_routes_use_mutate_guard(self):
        routes = ["/api/self/learning", "/api/self/host/refresh",
                  "/api/self/messages/push", "/api/self/chat",
                  "/api/self/deps", "/api/self/iterate", "/api/self/learn",
                  "/api/self/reflect", "/api/self/control"]
        for r in routes:
            with self.subTest(route=r):
                old = ('        if p == "%s":\n            if not self._guard():\n'
                       % r)
                self.assertNotIn(old, self.src,
                                 "写入口不得再用裸 _guard()：" + r)
                pat = ('        if p == "%s":\n'
                       '            if not self._guard(mutate=True):\n' % r)
                self.assertIn(pat, self.src, r)

    def test_self_iterate_specific(self):
        i = self.src.index('        if p == "/api/self/iterate":')
        seg = self.src[i:i + 260]
        self.assertIn("self._guard(mutate=True)", seg)

    def test_frontend_still_sends_csrf(self):
        js = APP_JS.read_text(encoding="utf-8")
        self.assertIn("X-CSRF-Token", js)
        self.assertIn("ensureCsrf()", js)


class TestVersions(unittest.TestCase):
    def test_app_version_and_release_doc(self):
        src = SERVER.read_text(encoding="utf-8")
        m = re.search(r'APP_VERSION\s*=\s*"(\d+\.\d+\.\d+)"', src)
        self.assertIsNotNone(m)
        ver = tuple(int(x) for x in m.group(1).split("."))
        self.assertGreaterEqual(ver, (2, 16, 665))
        self.assertTrue((ROOT / "docs" / "releases"
                         / ("app-V%s.md" % m.group(1))).is_file())
        idx = (ROOT / "dgtf_app" / "static" / "index.html").read_text(
            encoding="utf-8")
        self.assertIn(m.group(1) + "-release", idx)

    def test_sa_version(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 22))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
