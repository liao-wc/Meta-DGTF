# -*- coding: utf-8 -*-
import unittest
from dgtf_engine.sa.autonomy.review import Reviewer


class TestReviewerWrite(unittest.TestCase):
    def test_write_tool_verified(self):
        ev = [{"type": "file_write", "path": "tools/sa_suite_probe.py",
               "ok": True, "bytes": 17}]
        r = Reviewer(required=True).review(
            {"title": "[suite] DSH 巡检", "objective": "写探针文件"},
            {"evidence": ev}, {"ok": True, "evidence": ev}, use_model=False)
        self.assertTrue(r.get("ok"), r)
        self.assertIn("write_tool_verified", r.get("reasons") or [])


if __name__ == "__main__":
    unittest.main()
