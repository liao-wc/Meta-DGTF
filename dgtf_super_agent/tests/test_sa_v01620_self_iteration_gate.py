# -*- coding: utf-8 -*-
"""SA V0.16.20 判据：自迭代门禁真修复（路径规范化 / 稀疏测试 / 回滚 abort / 并发审批）。

覆盖：
  A：PROTECTED 路径被 "./"、"//"、"\\"、Windows 大小写、.git 组件绕过时仍拒绝；
     _apply_change 对受保护文件抛错、不写内容；正常 docs 路径仍允许；
  B：稀疏 worktree 携带 dgtf_super_agent/tests、scripts、packages 与代码树，
     测试文件在 worktree 内存在（不再“测试门形同虚设”）；
  C：revert 冲突后自动 git revert --abort，工作区干净、无 REVERT_HEAD；
  D：并发 approve/reject 只允许一个成功，git 事实与迭代记录一致；
  E：版本 ≥ 0.16.20。
"""
from __future__ import annotations

import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from dgtf_engine.sa import self_iteration as si
from dgtf_engine.sa.autonomy.worktree import WorktreeManager


def _make_repo(extra=None):
    root = Path(tempfile.mkdtemp())

    def g(*a):
        return subprocess.run(["git", "-c", "commit.gpgsign=false"] + list(a),
                              cwd=str(root), capture_output=True)

    g("init")
    g("config", "user.email", "sa@test")
    g("config", "user.name", "SA")
    (root / "base.txt").write_text("base", encoding="utf-8")
    for rel, content in (extra or {}).items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    g("add", "-A")
    g("commit", "-m", "base")
    return root, g


class _GateCase(unittest.TestCase):
    def setUp(self):
        self._fb = mock.patch.object(si, "_push_feedback", lambda *a, **k: None)
        self._fb.start()
        self._j = mock.patch(
            "dgtf_engine.sa.self_kernel.append_journal", lambda *a, **k: {})
        self._j.start()

    def tearDown(self):
        self._fb.stop()
        self._j.stop()


class TestProtectedPathBypass(unittest.TestCase):
    BAD = [
        "./dgtf_engine/sa/autonomy/safety.py",
        "dgtf_engine//sa/autonomy/safety.py",
        "dgtf_engine\\sa\\autonomy\\safety.py",
        "DGTF_ENGINE/SA/AUTONOMY/SAFETY.PY",
        "dgtf_engine/sa/self_iteration.py",
        "dgtf_engine/sa/self_budget.py",
        "dgtf_engine/sa/autonomy/worktree.py",
        "./.git/config",
        "docs/../dgtf_engine/sa/autonomy/safety.py",
        "sub/.env",
        "dgtf_memory/.access_token",
        "C:/Windows/system32/drivers/etc/hosts",
        "/etc/passwd",
    ]

    def test_protected_variants_rejected(self):
        for bad in self.BAD:
            with self.subTest(path=bad):
                with self.assertRaises(ValueError):
                    si._safe_rel(bad)

    def test_normal_paths_allowed(self):
        for good in ("docs/plan.md", "dgtf_super_agent/tests/test_x.py",
                     "dgtf_engine/sa/feature.py"):
            with self.subTest(path=good):
                self.assertEqual(si._safe_rel(good), good)

    def test_apply_change_blocks_protected_variant(self):
        with tempfile.TemporaryDirectory() as td:
            work = Path(td)
            p = work / "dgtf_engine" / "sa" / "autonomy" / "safety.py"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("ORIGINAL", encoding="utf-8")
            with self.assertRaises(ValueError):
                si._apply_change(work, {
                    "file": "./dgtf_engine/sa/autonomy/safety.py",
                    "content": "TAMPERED"})
            self.assertEqual(p.read_text(encoding="utf-8"), "ORIGINAL")
            si._apply_change(work, {"file": "docs/ok.md", "content": "ok"})
            self.assertEqual((work / "docs" / "ok.md").read_text(
                encoding="utf-8"), "ok")

    def test_propose_protected_variant_fails(self):
        root, _g = _make_repo({
            "dgtf_engine/sa/autonomy/safety.py": "ORIGINAL"})
        r = si.propose(root=root, hypothesis="bypass",
                       changes=[{"file": "./dgtf_engine/sa/autonomy/safety.py",
                                 "content": "TAMPERED"}])
        self.assertFalse(r.get("ok"))
        self.assertEqual((root / "dgtf_engine" / "sa" / "autonomy"
                          / "safety.py").read_text(encoding="utf-8"),
                         "ORIGINAL")


class TestSparseWorktreeTests(_GateCase):
    def test_sparse_includes_tests_and_code_tree(self):
        root, _g = _make_repo({
            "dgtf_engine/sa/x.py": "x = 1\n",
            "dgtf_engine/dgtf_v2/mod.py": "v = 2\n",
            "dgtf_super_agent/tests/test_x.py": "def test_x():\n    pass\n",
            "scripts/run.py": "print('run')\n",
            "packages/pkg.py": "pkg = 1\n",
        })
        wm = WorktreeManager(root)
        wt = wm.create(label="sparse test", sparse=True,
                       paths=["dgtf_engine/sa/x.py"])
        try:
            self.assertTrue(wt.get("ok"), wt)
            w = Path(wt["path"])
            self.assertTrue((w / "dgtf_super_agent" / "tests"
                             / "test_x.py").is_file(),
                            "worktree 必须带测试目录")
            self.assertTrue((w / "dgtf_engine" / "sa" / "x.py").is_file())
            self.assertTrue((w / "dgtf_engine" / "dgtf_v2" / "mod.py").is_file(),
                            "改 dgtf_engine 下代码时应带完整 dgtf_engine 树")
            self.assertTrue((w / "scripts" / "run.py").is_file())
            self.assertTrue((w / "packages" / "pkg.py").is_file())
        finally:
            wm.discard(wt)


class TestRollbackAbort(_GateCase):
    def test_revert_conflict_aborts_cleanly(self):
        root, g = _make_repo({"docs/probe.md": "base\n"})
        r = si.propose(root=root, hypothesis="edit probe",
                       changes=[{"file": "docs/probe.md", "content": "iter\n"}],
                       test_cmd="python -c \"print('ok')\"")
        self.assertTrue(r.get("ok"), r)
        d = si.decide(root=root, iteration_id=r["iteration"]["id"],
                      approve=True)
        self.assertTrue(d.get("ok"), d)
        # 主分支再提交一个冲突修改
        (root / "docs" / "probe.md").write_text("conflict\n", encoding="utf-8")
        g("add", "-A")
        g("commit", "-m", "conflict")
        rb = si.rollback(root=root, iteration_id=r["iteration"]["id"])
        self.assertFalse(rb.get("ok"))
        self.assertEqual(rb.get("error"), "revert_failed")
        self.assertTrue(rb.get("aborted"), rb)
        self.assertFalse((root / ".git" / "REVERT_HEAD").exists(),
                         "revert 冲突后必须 abort，不能留下 REVERT_HEAD")
        st = g("status", "--porcelain")
        self.assertEqual((st.stdout or b"").decode("utf-8", "replace").strip(),
                         "", "abort 后工作区应干净")
        self.assertEqual((root / "docs" / "probe.md").read_text(
            encoding="utf-8"), "conflict\n")


class TestConcurrentDecision(_GateCase):
    def test_approve_reject_race_single_winner(self):
        root, _g = _make_repo()
        r = si.propose(root=root, hypothesis="race",
                       changes=[{"file": "docs/race.md", "content": "x"}],
                       test_cmd="python -c \"print('ok')\"")
        self.assertTrue(r.get("ok"), r)
        iid = r["iteration"]["id"]
        barrier = threading.Barrier(2)
        out = {}

        def _run(name, approve):
            barrier.wait()
            out[name] = si.decide(root=root, iteration_id=iid,
                                  approve=approve)

        t1 = threading.Thread(target=_run, args=("approve", True))
        t2 = threading.Thread(target=_run, args=("reject", False))
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        oks = [k for k, v in out.items() if v.get("ok")]
        self.assertEqual(len(oks), 1, out)
        rec = si._load(root, iid)
        exists = (root / "docs" / "race.md").exists()
        if oks == ["approve"]:
            self.assertEqual(rec.get("status"), "merged")
            self.assertTrue(exists, "approve 赢时变更应已合并")
        else:
            self.assertEqual(rec.get("status"), "rejected")
            self.assertFalse(exists, "reject 赢时变更不应落盘")


class TestVersion(unittest.TestCase):
    def test_semver_ge(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(
            tuple(int(x) for x in SEMVER.split(".")), (0, 16, 20))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
