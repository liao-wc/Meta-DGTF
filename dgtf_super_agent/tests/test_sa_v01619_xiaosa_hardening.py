# -*- coding: utf-8 -*-
"""SA V0.16.19 判据：小SA 状态/日志并发安全 + 自迭代审批门 + 健康读取容错。

覆盖：
  A：并发 reflect_run 不丢 stats/recent_tasks；同一 run 并发只记一次；
     refresh_state 与 reflect_run 并发不互相覆盖；identity=null 自动修复；
  B：journal 超过 MAX_JOURNAL 自动保留最后 N 行且 seq 连续；
  C：global_memory 为顶层 list / {"items":[...]} 时计数正确；
     dsh_config.json 损坏时 _health 不抛错、permissions 留空；
  D：自迭代 approve=True 必须以审批台账 approved 为前提：审批缺失/已拒绝
     时拒绝 merge，且不落盘变更；正常批准路径仍可合并；
  E：版本 ≥ 0.16.19。
"""
from __future__ import annotations

import json
import subprocess
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import self_iteration as si
from dgtf_engine.sa import xiaosa as xs


class _XiaosaCase(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())
        self._orig = (xs.SELF_DIR, xs.STATE_PATH, xs.JOURNAL_PATH,
                      xs.AUTONOMY_DIR, xs.ROOT, xs.MAX_JOURNAL)
        xs.SELF_DIR = self.td / "self"
        xs.STATE_PATH = xs.SELF_DIR / "state.json"
        xs.JOURNAL_PATH = xs.SELF_DIR / "journal.jsonl"
        xs.AUTONOMY_DIR = self.td / "autonomy"
        xs.ROOT = self.td
        xs.SELF_DIR.mkdir(parents=True, exist_ok=True)
        self._obs = mock.patch(
            "dgtf_engine.sa.skill_lifecycle.observe_run", lambda *a, **k: {})
        self._obs.start()

    def tearDown(self):
        self._obs.stop()
        (xs.SELF_DIR, xs.STATE_PATH, xs.JOURNAL_PATH, xs.AUTONOMY_DIR,
         xs.ROOT, xs.MAX_JOURNAL) = self._orig


class TestConcurrentState(_XiaosaCase):
    def test_concurrent_reflect_no_lost_stats(self):
        n = 10

        def _one(i):
            return xs.reflect_run({"id": "r-%d" % i, "task": "t%d" % i,
                                   "status": "done", "final": "ok"})

        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(_one, range(n)))
        st = xs.load_state()
        self.assertEqual(st["stats"]["runs"], n)
        self.assertEqual(st["stats"]["done"], n)
        self.assertEqual(st["stats"]["reflections"], n)
        ids = {x.get("id") for x in st["recent_tasks"]}
        self.assertEqual(ids, {"r-%d" % i for i in range(n)})
        refs = [x for x in xs.journal(200) if x.get("type") == "reflection"]
        self.assertEqual(len(refs), n)

    def test_same_run_concurrent_idempotent(self):
        n = 8

        def _one(_i):
            return xs.reflect_run({"id": "same-run", "task": "t",
                                   "status": "done", "final": "ok"})

        with ThreadPoolExecutor(max_workers=8) as ex:
            list(ex.map(_one, range(n)))
        st = xs.load_state()
        self.assertEqual(st["stats"]["runs"], 1,
                         "同一 run 并发反思只能记一次")
        self.assertEqual(
            len([x for x in xs.journal(50)
                 if x.get("type") == "reflection" and x.get("ref") == "same-run"]),
            1)

    def test_refresh_and_reflect_do_not_overwrite_each_other(self):
        orig_caps = xs.capabilities
        # 拉长 refresh_state 在 load 之后的时间窗，制造可复现交错
        def slow_caps():
            time.sleep(0.02)
            return []

        xs.capabilities = slow_caps
        try:
            def _refresh():
                for _ in range(3):
                    xs.refresh_state()

            def _reflect(i):
                xs.reflect_run({"id": "mix-%d" % i, "task": "x",
                                "status": "done", "final": "ok"})

            th = threading.Thread(target=_refresh)
            th.start()
            with ThreadPoolExecutor(max_workers=6) as ex:
                list(ex.map(_reflect, range(8)))
            th.join()
        finally:
            xs.capabilities = orig_caps
        st = xs.load_state()
        self.assertEqual(st["stats"]["runs"], 8,
                         "refresh 不应覆盖并发 reflect 的统计")
        ids = {x.get("id") for x in st["recent_tasks"]}
        self.assertEqual(ids, {"mix-%d" % i for i in range(8)})

    def test_null_identity_repaired(self):
        xs.STATE_PATH.write_text(json.dumps({
            "schema": "meta_dgtf.self.v1", "identity": None,
            "stats": {}, "recent_tasks": []}), encoding="utf-8")
        st = xs.refresh_state()
        self.assertIsInstance(st.get("identity"), dict)
        self.assertEqual(st["identity"].get("name"), "小SA")


class TestJournalBounded(_XiaosaCase):
    def test_journal_trims_to_max_and_seq_continues(self):
        xs.MAX_JOURNAL = 3
        for i in range(5):
            xs.append_journal({"type": "t", "i": i})
        rows = xs.journal(100)
        self.assertEqual(len(rows), 3)
        self.assertEqual([r.get("i") for r in rows], [2, 3, 4])
        self.assertEqual([r.get("seq") for r in rows], [3, 4, 5])
        self.assertEqual(xs.journal(1)[0].get("seq"), 5)


class TestSnapshotRobustness(_XiaosaCase):
    def test_global_memory_list_and_items_dict(self):
        gm = self.td / "runs" / "v2main" / "global_memory.json"
        gm.parent.mkdir(parents=True, exist_ok=True)
        gm.write_text(json.dumps([{"a": 1}, {"a": 2}, {"a": 3}]),
                      encoding="utf-8")
        self.assertEqual(xs._memory_snapshot()["global_memory"], 3)
        gm.write_text(json.dumps({"items": [{"a": 1}, {"a": 2}]}),
                      encoding="utf-8")
        self.assertEqual(xs._memory_snapshot()["global_memory"], 2)

    def test_bad_dsh_config_does_not_break_health(self):
        cf = self.td / "dgtf_memory" / "dsh_config.json"
        cf.parent.mkdir(parents=True, exist_ok=True)
        cf.write_text("{not-json", encoding="utf-8")
        h = xs._health()
        self.assertEqual(h.get("permissions"), "")
        st = xs.refresh_state()
        self.assertIsInstance(st.get("health"), dict)

    def test_missing_dsh_config_health_unknown(self):
        h = xs._health()
        self.assertEqual(h.get("permissions"), "")
        self.assertIn("autonomy_state", h)


def _repo():
    root = Path(tempfile.mkdtemp())

    def g(*a):
        return subprocess.run(["git", "-c", "commit.gpgsign=false"] + list(a),
                              cwd=str(root), capture_output=True)

    g("init")
    g("config", "user.email", "sa@test")
    g("config", "user.name", "SA")
    (root / "base.txt").write_text("base", encoding="utf-8")
    g("add", "-A")
    g("commit", "-m", "base")
    return root, g


class TestIterationApprovalGate(unittest.TestCase):
    def setUp(self):
        self._fb = mock.patch.object(si, "_push_feedback", lambda *a, **k: None)
        self._fb.start()
        self._j = mock.patch(
            "dgtf_engine.sa.self_kernel.append_journal", lambda *a, **k: {})
        self._j.start()

    def tearDown(self):
        self._fb.stop()
        self._j.stop()

    def _propose(self, root, name):
        r = si.propose(root=root, hypothesis="probe " + name,
                       changes=[{"file": "docs/" + name + ".md",
                                 "content": "x"}],
                       test_cmd="python -c \"print('ok')\"")
        self.assertTrue(r.get("ok"), r)
        return r["iteration"]

    def test_missing_approval_blocks_merge(self):
        root, _g = _repo()
        rec = self._propose(root, "missing_approval")
        ap_path = (root / "dgtf_memory" / "autonomy" / "approvals.json")
        if ap_path.exists():
            ap_path.unlink()
        d = si.decide(root=root, iteration_id=rec["id"], approve=True)
        self.assertFalse(d.get("ok"))
        self.assertEqual(d.get("error"), "approval_not_approved")
        self.assertFalse((root / "docs" / "missing_approval.md").exists(),
                         "审批缺失时不得合并落盘")
        self.assertEqual(si._load(root, rec["id"]).get("status"),
                         "pending_approval")

    def test_rejected_approval_blocks_merge(self):
        root, _g = _repo()
        rec = self._propose(root, "rejected_approval")
        ap_path = root / "dgtf_memory" / "autonomy" / "approvals.json"
        data = json.loads(ap_path.read_text(encoding="utf-8"))
        for it in data.get("items") or []:
            if it.get("approval_id") == rec["approval_id"]:
                it["status"] = "rejected"
        ap_path.write_text(json.dumps(data, ensure_ascii=False),
                           encoding="utf-8")
        d = si.decide(root=root, iteration_id=rec["id"], approve=True)
        self.assertFalse(d.get("ok"))
        self.assertEqual(d.get("error"), "approval_not_approved")
        self.assertFalse((root / "docs" / "rejected_approval.md").exists())

    def test_normal_approval_still_merges(self):
        root, _g = _repo()
        rec = self._propose(root, "normal_approval")
        d = si.decide(root=root, iteration_id=rec["id"], approve=True)
        self.assertTrue(d.get("ok"), d)
        self.assertEqual(d["iteration"]["status"], "merged")
        self.assertTrue((root / "docs" / "normal_approval.md").is_file())


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 19))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
