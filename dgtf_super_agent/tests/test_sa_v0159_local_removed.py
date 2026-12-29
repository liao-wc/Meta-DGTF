# -*- coding: utf-8 -*-
"""SA V0.15.9 判据：冗余后端 local（旧 8773 QA 校验器）已清除。

覆盖：
  A：注册表不再含 local；LocalBackend 已从 backend_impls 移除；
  B：chat 仍由 local_llm 接住；local_only 链不含 local；
  C：版本号 0.15.9。
"""
from __future__ import annotations

import unittest

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa import backend_impls as bi


class TestLocalBackendRemoved(unittest.TestCase):
    def test_local_not_registered_or_defined(self):
        r = bi.build_registry()
        self.assertNotIn("local", r.names())
        self.assertIn("local_llm", r.names())
        self.assertFalse(hasattr(bi, "LocalBackend"))
        self.assertEqual(len(r.names()), 12)

    def test_plan_has_no_local_and_local_llm_leads_chat(self):
        r = bi.build_registry()
        p = bd.plan("用一句话解释缓存是什么", {}, r)
        self.assertNotIn("local", p["chain"])
        self.assertEqual(p["chosen"], "local_llm")
        self.assertFalse(any(u.get("name") == "local" for u in p["unavailable"]))
        p2 = bd.plan("用一句话解释缓存是什么",
                     {"local_only": True, "exclude_backends": ["remote"]}, r)
        self.assertNotIn("local", p2["chain"])
        self.assertIn("local_llm", p2["chain"])


class TestVersion(unittest.TestCase):
    def test_semver(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(tuple(int(x) for x in SEMVER.split(".")), (0, 15, 9))
        self.assertTrue(VERSION.startswith("V0.1"))


if __name__ == "__main__":
    unittest.main()
