# -*- coding: utf-8 -*-
"""SA V0.16.25 判据：小SA 学习验证真实性（只计相关真实成功 / 证据去重 /
晋升需两条不同证据），阻止 checks 按轮次空转与同证据双 validate 通胀。

覆盖：
  A：mark_check(evidence=...) 同一证据只计一次；两条不同证据才 validated；
     无 evidence 的旧调用语义不变；
  B：monitor 仅对“教训之后、与教训相关的真实成功任务”计数；同一成功被多轮
     轮询不重复计数；第二次不同成功才 validated；没有相关成功则 skipped 不计；
  C：promote 对没有 2 条不同 check_evidence 的 validated 教训拒绝晋升
     （insufficient_distinct_evidence，skill 保持 candidate）；有两条不同证据
     才 validate 两次 → active（success_count=2）；
  D：版本 ≥ 0.16.25。
"""
from __future__ import annotations

import importlib.util
import json
import tempfile
import time
import unittest
from pathlib import Path

from dgtf_engine.sa import failure_reflection as fr
from dgtf_engine.sa import lesson_remediation as lr
from dgtf_engine.sa import skill_lifecycle as sl

ROOT = Path(__file__).resolve().parents[2]


def _load_script(name):
    p = ROOT / "scripts" / (name + ".py")
    spec = importlib.util.spec_from_file_location("_v01625_" + name, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _LoopCase(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self._orig = (fr.LESSONS, fr.RECURRENCES, sl.SKILLS_DIR,
                      sl.SKILLS_PATH, sl.RETRIEVALS, lr.REMEDIATIONS,
                      lr.RECEIPTS)
        fr.LESSONS = self.td / "lessons.jsonl"
        fr.RECURRENCES = self.td / "recurrences.jsonl"
        sl.SKILLS_DIR = self.td
        sl.SKILLS_PATH = self.td / "skills.jsonl"
        sl.RETRIEVALS = self.td / "retrievals.jsonl"
        lr.REMEDIATIONS = self.td / "remediations.jsonl"
        lr.RECEIPTS = self.td / "receipts.jsonl"

    def tearDown(self):
        (fr.LESSONS, fr.RECURRENCES, sl.SKILLS_DIR, sl.SKILLS_PATH,
         sl.RETRIEVALS, lr.REMEDIATIONS, lr.RECEIPTS) = self._orig


class TestEvidenceDedup(_LoopCase):
    def test_same_evidence_counts_once(self):
        rec = fr.record("缓存击穿导致超时", "cache miss 无锁", "加锁",
                        "只回源一次")["lesson"]
        lid = rec["id"]
        r1 = fr.mark_check(lid, evidence="task:1")
        self.assertEqual(r1["lesson"]["checks"], 1)
        r2 = fr.mark_check(lid, evidence="task:1")
        self.assertTrue(r2.get("deduplicated"))
        self.assertEqual(fr._rows()[0]["checks"], 1)
        self.assertEqual(fr._rows()[0]["status"], "observing")
        r3 = fr.mark_check(lid, evidence="task:2")
        self.assertEqual(r3["lesson"]["checks"], 2)
        self.assertEqual(r3["lesson"]["status"], "validated")
        self.assertEqual(r3["lesson"]["check_evidence"], ["task:1", "task:2"])

    def test_legacy_without_evidence_still_validates_after_two(self):
        lid = fr.record("旧调用语义", "err", "fix", "verify")["lesson"]["id"]
        fr.mark_check(lid)
        fr.mark_check(lid)
        self.assertEqual(fr._rows()[0]["status"], "validated")


class TestMonitorOnlyRealSuccess(_LoopCase):
    def test_monitor_uses_relevant_success_and_dedups(self):
        m = _load_script("monitor_failure_lessons")
        m.OUT = self.td / "monitor.json"
        rec = fr.record("缓存击穿导致超时", "cache miss 无锁",
                        "加互斥锁并空值缓存", "只回源一次")["lesson"]
        lid = rec["id"]
        now = time.time()
        successes = [{"id": "t-ok-1", "ts": now + 2,
                      "text": "cache miss 无锁 缓存击穿 超时 修复 加锁"}]
        m.current_failures = lambda: []
        m.current_successes = lambda: list(successes)
        m.main()
        row = next(r for r in fr._rows() if r["id"] == lid)
        self.assertEqual(row["checks"], 1)
        self.assertEqual(row["status"], "observing")
        # 同一成功任务被下一轮再看到：不得再计数
        m.main()
        row = next(r for r in fr._rows() if r["id"] == lid)
        self.assertEqual(row["checks"], 1)
        # 第二条不同的相关成功才 validated
        successes.append({"id": "t-ok-2", "ts": now + 3,
                          "text": "缓存击穿 cache miss 超时 加锁结束"})
        m.main()
        row = next(r for r in fr._rows() if r["id"] == lid)
        self.assertEqual(row["checks"], 2)
        self.assertEqual(row["status"], "validated")

    def test_monitor_without_observation_skips_not_counts(self):
        m = _load_script("monitor_failure_lessons")
        m.OUT = self.td / "monitor.json"
        rec = fr.record("磁盘写满导致保存失败", "disk full", "清理",
                        "保存成功")["lesson"]
        m.current_failures = lambda: []
        m.current_successes = lambda: [{"id": "unrelated", "ts": time.time() + 2,
                                        "text": "你好 今天天气 查询 完成"}]
        m.main()
        row = next(r for r in fr._rows() if r["id"] == rec["id"])
        self.assertEqual(row["checks"], 0, "无关任务不得刷 clean check")
        self.assertEqual(row["status"], "observing")
        rep = json.loads(m.OUT.read_text(encoding="utf-8"))
        self.assertEqual(rep.get("skipped"), 1)


class TestPromoteNeedsDistinctEvidence(_LoopCase):
    def test_validated_without_two_distinct_evidence_not_promoted(self):
        p = _load_script("promote_validated_lessons")
        p.OUT = self.td / "promote.json"
        rec = fr.record("缓存击穿导致超时", "cache miss", "加锁",
                        "回源一次")["lesson"]
        sid = sl.propose("缓存击穿修复", steps=["加锁"])["skill"]["id"]
        fr.link_skill(rec["id"], sid)
        fr.mark_check(rec["id"])
        fr.mark_check(rec["id"])  # legacy 无 evidence 也 validated
        p.main()
        skill = next(r for r in sl._load() if r["id"] == sid)
        self.assertEqual(skill["status"], "candidate")
        self.assertEqual(skill["success_count"], 0)
        rep = json.loads(p.OUT.read_text(encoding="utf-8"))
        r0 = next(x for x in rep["results"] if x.get("lesson") == rec["id"])
        self.assertEqual(r0.get("reason"), "insufficient_distinct_evidence")

    def test_two_distinct_evidence_promotes_active(self):
        p = _load_script("promote_validated_lessons")
        p.OUT = self.td / "promote.json"
        rec = fr.record("缓存击穿导致超时", "cache miss", "加锁",
                        "回源一次")["lesson"]
        sid = sl.propose("缓存击穿修复", steps=["加锁"])["skill"]["id"]
        fr.link_skill(rec["id"], sid)
        fr.mark_check(rec["id"], evidence="task:a")
        fr.mark_check(rec["id"], evidence="task:b")
        p.main()
        skill = next(r for r in sl._load() if r["id"] == sid)
        self.assertEqual(skill["status"], "active")
        self.assertEqual(skill["success_count"], 2)
        self.assertEqual(len(set(skill.get("evidence") or [])), 2)
        rep = json.loads(p.OUT.read_text(encoding="utf-8"))
        r0 = next(x for x in rep["results"] if x.get("lesson") == rec["id"])
        self.assertTrue(r0.get("ok"))
        self.assertEqual(r0.get("final_status"), "active")
        # 幂等重跑：already_active，不继续加 success_count
        p.main()
        skill2 = next(r for r in sl._load() if r["id"] == sid)
        self.assertEqual(skill2["success_count"], 2)


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 25))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
