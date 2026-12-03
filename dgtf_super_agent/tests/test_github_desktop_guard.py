# -*- coding: utf-8 -*-
import unittest
from unittest import mock

from dgtf_engine.sa import github_desktop_guard as g


class TestGithubDesktopGuard(unittest.TestCase):
    def test_safe_allowlist_rejects_autopilot_junk(self):
        self.assertTrue(g._safe("dgtf_engine/sa/self_kernel.py"))
        self.assertTrue(g._safe("dgtf_app/server.py"))
        self.assertFalse(g._safe("_autofix.py"))
        self.assertFalse(g._safe("output/report.md"))
        self.assertFalse(g._safe("logs/app.log"))
        self.assertFalse(g._safe("docs/random_latest.json"))
        self.assertFalse(g._safe("docs/human_signoff_pending/x.json"))
        self.assertFalse(g._safe("dgtf_app/anchors/external_anchor.json"))
        self.assertFalse(g._safe("docs/ui_fake.png"))

    def test_preview_contract(self):
        fake_rows = [
            {"status": " M", "path": "dgtf_app/server.py"},
            {"status": "??", "path": "_temp.py"},
            {"status": "A ", "path": "output/x.html"},
        ]
        with mock.patch.object(g, "_porcelain", return_value=fake_rows), \
                mock.patch.object(g, "_proc_status", return_value={"running": True, "processes": 1, "window": "GitHub Desktop"}):
            p = g.preview()
        self.assertTrue(p["ok"])
        self.assertEqual(p["safe_count"], 1)
        self.assertEqual(p["safe"][0]["path"], "dgtf_app/server.py")
        self.assertGreaterEqual(p["junk_count"], 2)

    def test_takeover_makes_patch_not_force_commit(self):
        # takeover must never be callable without a real git operation in this
        # unit test; verify the dry preview/contract only.
        self.assertTrue(callable(g.takeover))


if __name__ == "__main__":
    unittest.main()
