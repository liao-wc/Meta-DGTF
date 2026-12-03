# -*- coding: utf-8 -*-
import subprocess
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa import self_iteration as si


def _repo():
    root = Path(tempfile.mkdtemp())
    def g(*a):
        return subprocess.run(["git", "-c", "commit.gpgsign=false"] + list(a),
                              cwd=str(root), capture_output=True)
    g("init"); g("config", "user.email", "sa@test")
    g("config", "user.name", "SA")
    (root / "base.txt").write_text("base", encoding="utf-8")
    g("add", "-A"); g("commit", "-m", "base")
    return root, g


class TestSelfIteration(unittest.TestCase):
    def test_propose_approve_merge(self):
        root, g = _repo()
        r = si.propose(root=root, hypothesis="add probe",
                       changes=[{"file": "docs/probe.md", "content": "probe"}],
                       test_cmd="python -c \"print('ok')\"")
        self.assertTrue(r.get("ok"))
        rec = r["iteration"]
        self.assertEqual(rec["status"], "pending_approval")
        self.assertFalse((root / "docs" / "probe.md").exists())
        d = si.decide(root=root, iteration_id=rec["id"], approve=True)
        self.assertTrue(d.get("ok"))
        self.assertEqual(d["iteration"]["status"], "merged")
        self.assertTrue((root / "docs" / "probe.md").is_file())
        rb = si.rollback(root=root, iteration_id=rec["id"])
        self.assertTrue(rb.get("ok"))
        self.assertFalse((root / "docs" / "probe.md").exists())

    def test_reject_discards(self):
        root, g = _repo()
        r = si.propose(root=root, hypothesis="reject probe",
                       changes=[{"file": "docs/reject.md", "content": "x"}])
        rec = r["iteration"]
        d = si.decide(root=root, iteration_id=rec["id"], approve=False)
        self.assertTrue(d.get("ok"))
        self.assertEqual(d["iteration"]["status"], "rejected")
        self.assertFalse((root / "docs" / "reject.md").exists())

    def test_failed_tests_discard(self):
        root, g = _repo()
        r = si.propose(root=root, hypothesis="bad test",
                       changes=[{"file": "docs/bad.md", "content": "x"}],
                       test_cmd="python -c \"import sys; sys.exit(1)\"")
        self.assertFalse(r.get("ok"))
        self.assertEqual(r["iteration"]["status"], "failed")
        self.assertFalse((root / "docs" / "bad.md").exists())

    def test_dirty_main_blocks_merge(self):
        root, g = _repo()
        r = si.propose(root=root, hypothesis="dirty guard",
                       changes=[{"file": "docs/dirty.md", "content": "x"}])
        rec = r["iteration"]
        (root / "base.txt").write_text("dirty", encoding="utf-8")
        d = si.decide(root=root, iteration_id=rec["id"], approve=True)
        self.assertFalse(d.get("ok"))
        self.assertEqual(d["iteration"]["status"], "merge_failed")
        self.assertFalse((root / "docs" / "dirty.md").exists())

    def test_list_contract(self):
        root, g = _repo()
        self.assertTrue(si.list_iterations(root=root).get("ok"))


if __name__ == "__main__":
    unittest.main()
