# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from dgtf_engine.sa.autonomy import goal_store as gs


class TestAtomicWrite(unittest.TestCase):
    def test_replace_retries_then_succeeds(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "goals.json"
            orig = gs.os.replace
            calls = {"n": 0}

            def flaky(src, dst):
                calls["n"] += 1
                if calls["n"] <= 3:
                    raise PermissionError("locked")
                return orig(src, dst)

            with mock.patch.object(gs.os, "replace", side_effect=flaky):
                gs._atomic_write(p, {"goals": [1]})
            self.assertGreaterEqual(calls["n"], 4)
            self.assertIn("1", p.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
