# -*- coding: utf-8 -*-
"""SA V0.15.4 判据：迁移后路径清扫（学习/隔离 worker/源码计数）。

覆盖：
  A：isolated_worker.runner_path 指向 dgtf_engine/sa/autonomous_runner.py 且存在；
  B：code_learning / project_learning 的 SRC 指向 dgtf_engine/sa（非空）；
  C：learning_agenda / self_curriculum 源码计数与 evidence 指向新路径。
"""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class TestMigratedPaths(unittest.TestCase):
    def test_isolated_worker_runner_exists(self):
        from dgtf_engine.sa import isolated_worker as w
        p = w.runner_path(ROOT)
        self.assertTrue(p.is_file(), str(p))
        self.assertEqual(p.parent.name, "sa")
        self.assertEqual(p.parent.parent.name, "dgtf_engine")

    def test_learning_src_points_to_sa_engine(self):
        from dgtf_engine.sa import code_learning, project_learning
        for mod in (code_learning, project_learning):
            self.assertEqual(Path(mod.SRC).resolve(),
                             (ROOT / "dgtf_engine" / "sa").resolve())
            n = len(list(Path(mod.SRC).rglob("*.py")))
            self.assertGreater(n, 100, "%s SRC py=%d" % (mod.__name__, n))

    def test_probe_and_curriculum_count_new_path(self):
        from dgtf_engine.sa import learning_agenda as la
        from dgtf_engine.sa import self_curriculum as sc
        f = la._probe_dgtf()
        self.assertGreater(int((f.get("facts") or {}).get("code_files") or 0),
                           100, str(f)[:200])
        c = sc._code()
        self.assertIn("dgtf_engine/sa", str(c.get("evidence") or []))
        self.assertNotIn("代码/证据复查：0 ", str(c.get("summary") or ""))

    def test_version_bumped(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(tuple(int(x) for x in SEMVER.split(".")), (0, 15, 4))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
