# -*- coding: utf-8 -*-
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "dgtf_app"))


class TestLocalAutonomy(unittest.TestCase):
    def test_status_and_selftest(self):
        import agent_console as ac
        status = ac.local_autonomy_status()
        self.assertEqual(status.get("schema"), "meta_dgtf.local_autonomy.v1")
        if not status.get("ok"):
            self.skipTest("local chain not ready: %s" % status.get("checks"))
        out = ac.local_autonomy_selftest()
        self.assertTrue(out["ok"])
        self.assertFalse(out["dsh_required"])
        self.assertFalse(out["remote_api_enabled"])
        self.assertTrue(out["final"])


if __name__ == "__main__":
    unittest.main()
