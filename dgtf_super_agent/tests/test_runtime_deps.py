# -*- coding: utf-8 -*-
import unittest

from dgtf_engine.sa import runtime_deps as rd


class TestRuntimeDeps(unittest.TestCase):
    def test_paths_on_d_drive(self):
        p = rd.paths()
        self.assertIn("deps", p)
        self.assertIn("cache", p)
        self.assertIn("pip_cache", p)

    def test_status_contract(self):
        s = rd.status()
        self.assertIn("dir", s)
        self.assertIn("paths", s)
        self.assertIn("installed", s)

    def test_bad_spec_rejected(self):
        r = rd.ensure_install(["bad spec; rm -rf"])
        self.assertFalse(r.get("ok"))


if __name__ == "__main__":
    unittest.main()
