# -*- coding: utf-8 -*-
"""SA V0.16.28 判据：历史污染 lesson/skill 的对账清理（dry-run / apply / 幂等/备份）。

覆盖：
  A：dry-run 不改文件，只报告 would_fix；
  B：apply：无 check_evidence 的 validated lesson → observing/checks=0；其 linked
     active skill → candidate/success=0（legacy 字段保留），备份文件生成；
  C：有两条不同 check_evidence 的 validated lesson 与其 active skill 保留；
     非 lesson 链接的 active 技能保留；
  D：再跑 apply 幂等，无新的 fixed；
  E：版本 ≥ 0.16.28。
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa import failure_reflection as fr
from dgtf_engine.sa import skill_lifecycle as sl

ROOT = Path(__file__).resolve().parents[2]


def _load_script(name):
    p = ROOT / "scripts" / (name + ".py")
    spec = importlib.util.spec_from_file_location("_v01628_" + name, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestReconcile(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self._orig = (fr.LESSONS, fr.RECURRENCES, sl.SKILLS_DIR,
                      sl.SKILLS_PATH, sl.RETRIEVALS)
        fr.LESSONS = self.td / "lessons.jsonl"
        fr.RECURRENCES = self.td / "recurrences.jsonl"
        sl.SKILLS_DIR = self.td
        sl.SKILLS_PATH = self.td / "skills.jsonl"
        sl.RETRIEVALS = self.td / "retrievals.jsonl"
        self.p = _load_script("reconcile_lesson_skills")
        self.p.ROOT = self.td
        self.p.OUT = self.td / "report.json"
        # 1) 污染教训：无 evidence，2 次 mark_check 也 validated；技能被双 validate active
        self.bad = fr.record("失败教训：cancelled：水的沸点", "cancel", "x", "y")["lesson"]
        self.bad_sid = sl.propose("失败教训：cancelled：水的沸点",
                                  steps=["x"])["skill"]["id"]
        fr.link_skill(self.bad["id"], self.bad_sid)
        fr.mark_check(self.bad["id"])
        fr.mark_check(self.bad["id"])
        sl.validate(self.bad_sid, True, "t")
        sl.validate(self.bad_sid, True, "t")
        # 2) 有两条不同真实证据的教训与技能
        self.good = fr.record("修复教训：真实回归", "err", "fix", "verify")["lesson"]
        self.good_sid = sl.propose("修复教训：真实回归",
                                   steps=["fix"])["skill"]["id"]
        fr.link_skill(self.good["id"], self.good_sid)
        fr.mark_check(self.good["id"], evidence="task:a")
        fr.mark_check(self.good["id"], evidence="task:b")
        sl.validate(self.good_sid, True, "lesson:g|task:a")
        sl.validate(self.good_sid, True, "lesson:g|task:b")
        # 3) 非 lesson 链接的 active 技能
        self.plain_sid = sl.propose("本机资产盘点", steps=["psutil"])["skill"]["id"]
        sl.validate(self.plain_sid, True, "p1")
        sl.validate(self.plain_sid, True, "p2")

    def tearDown(self):
        (fr.LESSONS, fr.RECURRENCES, sl.SKILLS_DIR, sl.SKILLS_PATH,
         sl.RETRIEVALS) = self._orig

    def _skill(self, sid):
        return next(r for r in sl._load() if r["id"] == sid)

    def _lesson(self, lid):
        return next(r for r in fr._rows() if r["id"] == lid)

    def test_dry_run_and_apply(self):
        before_l = fr.LESSONS.read_text(encoding="utf-8")
        before_s = sl.SKILLS_PATH.read_text(encoding="utf-8")
        rep0 = self.p.reconcile(apply=False)
        self.assertFalse(rep0["applied"])
        self.assertEqual(len(rep0["audit"]["fixed_lessons"]), 1)
        self.assertEqual(len(rep0["audit"]["fixed_skills"]), 1)
        self.assertEqual(fr.LESSONS.read_text(encoding="utf-8"), before_l)
        self.assertEqual(sl.SKILLS_PATH.read_text(encoding="utf-8"), before_s)

        rep = self.p.reconcile(apply=True)
        self.assertTrue(rep["applied"])
        self.assertEqual(rep["fixed_lessons"], [self.bad["id"]])
        self.assertEqual(rep["fixed_skills"], [self.bad_sid])
        bad_l = self._lesson(self.bad["id"])
        self.assertEqual(bad_l["status"], "observing")
        self.assertEqual(bad_l["checks"], 0)
        self.assertEqual(bad_l["legacy_checks"], 2)
        bad_s = self._skill(self.bad_sid)
        self.assertEqual(bad_s["status"], "candidate")
        self.assertEqual(bad_s["success_count"], 0)
        self.assertEqual(bad_s["legacy_success_count"], 2)
        self.assertTrue(bad_s.get("legacy_evidence"))
        # 证据充足的 lesson/skill、非 lesson active 不动
        self.assertEqual(self._lesson(self.good["id"])["status"], "validated")
        self.assertEqual(self._skill(self.good_sid)["status"], "active")
        self.assertEqual(self._skill(self.good_sid)["success_count"], 2)
        self.assertEqual(self._skill(self.plain_sid)["status"], "active")
        # 备份存在
        self.assertGreaterEqual(len(rep.get("backups") or []), 2)
        for b in rep.get("backups") or []:
            self.assertTrue(Path(b).is_file())

    def test_apply_idempotent(self):
        r1 = self.p.reconcile(apply=True)
        self.assertEqual(len(r1["fixed_lessons"]), 1)
        r2 = self.p.reconcile(apply=True)
        self.assertEqual(r2["fixed_lessons"], [])
        self.assertEqual(r2["fixed_skills"], [])
        self.assertEqual(len(r2["audit"]["fixed_lessons"]), 0)
        self.assertEqual(len(r2["audit"]["fixed_skills"]), 0)


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 28))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
