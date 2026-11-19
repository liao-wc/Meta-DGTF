# -*- coding: utf-8 -*-
"""App 总守护接管：app_service_supervisor 让位/回退的行为。"""
from __future__ import annotations

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import app_service_supervisor as sup  # noqa: E402


class TestChiefDeferral(unittest.TestCase):
    def setUp(self):
        self._saved = {}
        for name in ("_state_load", "_state_save", "_ensure_chief", "_healthy",
                     "_port_open", "_chief_alive", "_start_app", "_log"):
            self._saved[name] = getattr(sup, name)
        sup._state_save = lambda st: None
        sup._log = lambda msg: None
        self._saved_sleep = sup.time.sleep
        sup.time.sleep = lambda s: None

    def tearDown(self):
        for name, fn in self._saved.items():
            setattr(sup, name, fn)
        sup.time.sleep = self._saved_sleep

    def test_defers_to_chief_when_app_down(self):
        sup._state_load = lambda: {}
        sup._ensure_chief = lambda st: False
        sup._healthy = lambda: False
        sup._port_open = lambda: False
        sup._chief_alive = lambda: True

        def _nope():
            raise AssertionError("must defer to chief, not start app")
        sup._start_app = _nope
        out = sup.tick()
        self.assertEqual(out.get("action"), "defer_chief")

    def test_falls_back_after_defer_window(self):
        now = time.time()
        st = {"chief_defer_since": now - 120}
        sup._state_load = lambda: dict(st)
        sup._ensure_chief = lambda s: False
        seq = [False, True]
        sup._healthy = lambda: seq.pop(0) if seq else True
        sup._port_open = lambda: False
        sup._chief_alive = lambda: True
        sup._start_app = lambda: 999
        out = sup.tick()
        self.assertEqual(out.get("action"), "started")
        self.assertEqual(out.get("pid"), 999)

    def test_chief_alive_requires_fresh_unstopped_pid(self):
        with tempfile.TemporaryDirectory() as td:
            hb = Path(td) / "hb.json"
            old_hb, old_pid = sup.CHIEF_HB, sup._pid_alive
            sup.CHIEF_HB = hb
            sup._pid_alive = lambda pid: True
            try:
                hb.write_text(json.dumps({"ts": time.time(), "pid": 42,
                                          "stopped": False}), encoding="utf-8")
                self.assertTrue(sup._chief_alive())
                hb.write_text(json.dumps({"ts": time.time(), "pid": 42,
                                          "stopped": True}), encoding="utf-8")
                self.assertFalse(sup._chief_alive())
                hb.write_text(json.dumps({"ts": time.time() - 600, "pid": 42}),
                              encoding="utf-8")
                self.assertFalse(sup._chief_alive())
            finally:
                sup.CHIEF_HB, sup._pid_alive = old_hb, old_pid


if __name__ == "__main__":
    unittest.main()
