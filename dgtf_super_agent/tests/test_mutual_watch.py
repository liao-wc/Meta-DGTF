# -*- coding: utf-8 -*-
"""HMAC mutual-supervision records must detect tampering."""
from __future__ import annotations
import tempfile
from pathlib import Path
import unittest
from unittest import mock

from dgtf_engine.sa import mutual_watch as mw

class TestMutualWatch(unittest.TestCase):
    def test_signed_checkin_and_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with mock.patch.object(mw, "MUTUAL_DIR", root / "mutual"), \
                    mock.patch.object(mw, "KEY_FILE", root / "mutual.key"):
                mw.write_signed("agent", {"agent_id": "lead",
                                          "backend": {"ok": True}})
                ok, rec, err = mw.read_verified("agent")
                self.assertTrue(ok, err)
                self.assertEqual(rec.get("agent_id"), "lead")
                p = mw.MUTUAL_DIR / "agent_checkin.json"
                import json
                d = json.loads(p.read_text(encoding="utf-8"))
                d["agent_id"] = "tampered"
                p.write_text(json.dumps(d), encoding="utf-8")
                ok2, rec2, err2 = mw.read_verified("agent")
                self.assertFalse(ok2)
                self.assertIn("bad_signature", err2)

    def test_missing_record(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with mock.patch.object(mw, "MUTUAL_DIR", root / "mutual"), \
                    mock.patch.object(mw, "KEY_FILE", root / "mutual.key"):
                ok, rec, err = mw.read_verified("backend")
                self.assertFalse(ok)
                self.assertIn("missing", err)

if __name__ == "__main__":
    unittest.main()
