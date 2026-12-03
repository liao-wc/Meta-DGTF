# -*- coding: utf-8 -*-
"""DSH 巡检传感器的“历史错误 vs 当前失败”判据。"""
from __future__ import annotations

import json
import tempfile
import time
import unittest
from pathlib import Path

from dgtf_engine.sa.autonomy.sensors import (
    _classify_app_checks, _classify_dsh, _dsh_guard_health,
    _local_chain_degraded)


class TestDSHGuardSensor(unittest.TestCase):
    def _root(self, td, rec):
        root = Path(td)
        d = root / "dgtf_memory"
        d.mkdir(parents=True, exist_ok=True)
        (d / "dsh_guard.json").write_text(json.dumps(rec), encoding="utf-8")
        return root

    def test_local_chain_by_design_suppressed(self):
        h = {"local_chain": {"ok": False},
             "local_autonomy": {"ok": False, "by_design": True}}
        self.assertFalse(_local_chain_degraded(h))
        h2 = {"local_chain": {"ok": False, "by_design": True}}
        self.assertFalse(_local_chain_degraded(h2))

    def test_local_chain_real_degradation_reported(self):
        h = {"local_chain": {"ok": False},
             "local_autonomy": {"ok": False, "by_design": False}}
        self.assertTrue(_local_chain_degraded(h))
        self.assertFalse(_local_chain_degraded({"local_chain": {"ok": True}}))

    def test_app_checks_dsh_busy(self):
        failed, busy, flag = _classify_app_checks(
            ["dsh_web", "dsh_headless"], True)
        self.assertEqual(failed, [])
        self.assertEqual(busy, ["dsh_web", "dsh_headless"])
        self.assertTrue(flag)
        failed2, busy2, flag2 = _classify_app_checks(["dsh_web"], False)
        self.assertEqual(failed2, ["dsh_web"])
        self.assertEqual(busy2, [])
        self.assertFalse(flag2)
        failed3, busy3, flag3 = _classify_app_checks(
            ["dsh_web", "outputs_dir"], True)
        self.assertEqual(failed3, ["dsh_web", "outputs_dir"])
        self.assertFalse(flag3)

    def test_dsh_busy_when_gui_running(self):
        d = _classify_dsh({"ok": False, "state": "not_dsh"}, True)
        self.assertTrue(d["ok"])
        self.assertEqual(d["state"], "busy")
        self.assertTrue(d["busy"])
        self.assertEqual(d["app_state"], "not_dsh")
        d2 = _classify_dsh({"ok": False, "state": "not_dsh"}, False)
        self.assertFalse(d2["ok"])
        self.assertEqual(d2["state"], "not_dsh")
        self.assertFalse(d2["busy"])

    def test_historical_timeout_is_not_active_failure(self):
        now = time.time()
        rec = {"enabled": True, "interval": 43200, "last_tick": now,
               "last_error": "guard receipt timeout guard-x",
               "pending_dispatch": "", "next_due_at": now + 20000,
               "last_result": "等待下一轮巡检"}
        with tempfile.TemporaryDirectory() as td:
            h = _dsh_guard_health(self._root(td, rec))
        self.assertTrue(h["ok"])
        self.assertFalse(h["error_active"])
        self.assertTrue(h["last_error_historical"])

    def test_pending_or_overdue_error_is_active(self):
        now = time.time()
        rec = {"enabled": True, "interval": 600, "last_tick": now,
               "last_error": "guard receipt timeout guard-y",
               "pending_dispatch": "guard-y", "next_due_at": now + 600}
        with tempfile.TemporaryDirectory() as td:
            h = _dsh_guard_health(self._root(td, rec))
        self.assertFalse(h["ok"])
        self.assertTrue(h["error_active"])

    def test_stalled_patrol_is_detected(self):
        now = time.time()
        rec = {"enabled": True, "interval": 60,
               "last_tick": now - 100000, "last_error": "",
               "pending_dispatch": "", "next_due_at": now + 60}
        with tempfile.TemporaryDirectory() as td:
            h = _dsh_guard_health(self._root(td, rec))
        self.assertTrue(h["stalled"])
        self.assertFalse(h["ok"])


if __name__ == "__main__":
    unittest.main()
