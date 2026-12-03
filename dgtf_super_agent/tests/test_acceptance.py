# -*- coding: utf-8 -*-
import unittest

from dgtf_engine.sa.acceptance import report


class TestAcceptance(unittest.TestCase):
    def test_report_shape(self):
        out = report()
        self.assertIn("ok", out)
        self.assertGreaterEqual(out["dsh"]["package_count"], 300)
        self.assertGreaterEqual(out["features"]["implemented"], 1)
        self.assertIn("profile", out["config"])
        self.assertIn("checks", out)
        self.assertTrue(any(x.get("name") == "dsh_snapshot" for x in out["checks"]))
        self.assertIn("workflow_jobs", out)
        self.assertIn("team_tasks", out)
        self.assertIn("jobs", out)

    def test_checks_present(self):
        out = report()
        for name in ("dsh_snapshot", "imported_skills", "retention"):
            self.assertTrue(any(x.get("name") == name for x in out["checks"]),
                            name)


if __name__ == "__main__":
    unittest.main()
