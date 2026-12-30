# -*- coding: utf-8 -*-
"""SA V0.16.26 判据：小SA 跨进程文件锁（state/journal、budget、approvals）。

覆盖：
  A：3 个独立进程并发 reflect_run（各 8 次）：state.stats.runs=24、
     journal reflection=24，不丢更新；
  B：3 个独立进程并发 self_budget.consume（各 5 次）：used=15，不丢额度；
  C：3 个独立进程并发 ApprovalStore.request（不同 goal）：3 条都在；
  D：exclusive 同线程可重入；锁文件存在但数据文件无 .tmp 残留；
  E：版本 ≥ 0.16.26。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa.file_lock import exclusive
from dgtf_engine.sa import xiaosa as xs

ROOT = Path(__file__).resolve().parents[2]

_XS_CHILD = r'''
import sys
from pathlib import Path
from dgtf_engine.sa import xiaosa as xs
p = Path(sys.argv[1]); tag = sys.argv[2]
xs.SELF_DIR = p / "self"; xs.STATE_PATH = xs.SELF_DIR / "state.json"
xs.JOURNAL_PATH = xs.SELF_DIR / "journal.jsonl"
xs.AUTONOMY_DIR = p / "autonomy"
for i in range(8):
    xs.reflect_run({"id": tag + "-" + str(i), "task": "cross", "status": "done", "final": "ok"})
'''

_BUDGET_CHILD = r'''
import sys
from dgtf_engine.sa import self_budget as sb
root = sys.argv[1]
for _ in range(5):
    r = sb.consume("self_iterations", 1, root=root)
    if not r.get("ok"):
        raise SystemExit("consume failed: %r" % (r,))
'''

_APPROVAL_CHILD = r'''
import sys
from dgtf_engine.sa.autonomy.safety import ApprovalStore
root, tag = sys.argv[1], sys.argv[2]
st = ApprovalStore(root)
for i in range(3):
    st.request({"id": tag + "-" + str(i), "title": "cross " + tag},
               {"task": "approval probe"})
'''


def _run_children(code, args_list):
    procs = []
    for args in args_list:
        procs.append(subprocess.Popen(
            [sys.executable, "-c", code] + [str(a) for a in args],
            cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE))
    out = []
    for p in procs:
        so, se = p.communicate(timeout=90)
        out.append((p.returncode, (so or b"").decode("utf-8", "replace"),
                    (se or b"").decode("utf-8", "replace")))
    return out


class _CrossCase(unittest.TestCase):
    def setUp(self):
        self.td = Path(tempfile.mkdtemp())

    def tearDown(self):
        pass


class TestCrossProcessState(_CrossCase):
    def test_three_processes_reflect_no_lost_updates(self):
        runs = _run_children(_XS_CHILD, [
            (self.td, "p1"), (self.td, "p2"), (self.td, "p3")])
        for rc, so, se in runs:
            self.assertEqual(rc, 0, "child failed: %s %s" % (so, se))
        old = (xs.SELF_DIR, xs.STATE_PATH, xs.JOURNAL_PATH, xs.AUTONOMY_DIR)
        try:
            xs.SELF_DIR = self.td / "self"
            xs.STATE_PATH = xs.SELF_DIR / "state.json"
            xs.JOURNAL_PATH = xs.SELF_DIR / "journal.jsonl"
            xs.AUTONOMY_DIR = self.td / "autonomy"
            st = xs.load_state()
            self.assertEqual(st["stats"]["runs"], 24,
                             "跨进程并发 reflect 不得丢 stats")
            rows = [r for r in xs.journal(200) if r.get("type") == "reflection"]
            self.assertEqual(len(rows), 24)
            seqs = [r.get("seq") for r in xs.journal(200)]
            self.assertEqual(seqs, list(range(1, 25)),
                             "跨进程 journal seq 必须连续不重复")
        finally:
            (xs.SELF_DIR, xs.STATE_PATH, xs.JOURNAL_PATH,
             xs.AUTONOMY_DIR) = old


class TestCrossProcessBudget(_CrossCase):
    def test_three_processes_consume_all_counted(self):
        from dgtf_engine.sa import self_budget as sb
        runs = _run_children(_BUDGET_CHILD, [
            (self.td,), (self.td,), (self.td,)])
        for rc, so, se in runs:
            self.assertEqual(rc, 0, "child failed: %s %s" % (so, se))
        d = sb.load(self.td)
        self.assertEqual(d["used"]["self_iterations"], 15,
                         "跨进程 consume 不得丢额度")
        self.assertEqual(list(self.td.glob("dgtf_memory/self/*.tmp-*")), [])


class TestCrossProcessApprovals(_CrossCase):
    def test_three_processes_request_all_recorded(self):
        from dgtf_engine.sa.autonomy.safety import ApprovalStore
        runs = _run_children(_APPROVAL_CHILD, [
            (self.td, "a"), (self.td, "b"), (self.td, "c")])
        for rc, so, se in runs:
            self.assertEqual(rc, 0, "child failed: %s %s" % (so, se))
        st = ApprovalStore(self.td)
        ids = {str(x.get("goal_id")) for x in st._load().get("items") or []}
        self.assertEqual(len(ids), 9, "9 个审批请求都应在台账里")


class TestLockReentrant(_CrossCase):
    def test_same_thread_reentrant_and_file_created(self):
        p = self.td / "data.json"
        with exclusive(p):
            with exclusive(p):
                p.write_text("{}", encoding="utf-8")
        self.assertTrue((self.td / "data.json.lock").is_file())


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 26))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
