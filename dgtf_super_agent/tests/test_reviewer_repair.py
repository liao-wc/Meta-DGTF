# -*- coding: utf-8 -*-
import unittest
from dgtf_engine.sa.autonomy.review import Reviewer


class TestReviewerRepair(unittest.TestCase):
    def test_repair_patch_verified(self):
        ev = [{"type": "file_patch", "path": "tmp/x.py", "ok": True}]
        r = Reviewer(required=True).review(
            {"title": "补修复探针", "objective": "修复 tmp/x.py 的内容"},
            {"evidence": ev}, {"ok": True, "evidence": ev},
            use_model=False)
        self.assertTrue(r.get("ok"), r)
        self.assertEqual(r.get("source"), "deterministic")
        self.assertIn("repair_patch_verified", r.get("reasons") or [])


if __name__ == "__main__":
    unittest.main()
