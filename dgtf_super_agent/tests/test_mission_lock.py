# -*- coding: utf-8 -*-
"""mission 锁与 owner 判活：防止僵尸锁/误认领。"""
from __future__ import annotations

import os
import tempfile
import time
import unittest

from dgtf_super_agent.src import mission


class TestMissionLock(unittest.TestCase):
    def test_pid_alive_windows_safe(self):
        self.assertTrue(mission._pid_alive(os.getpid()))
        self.assertFalse(mission._pid_alive(99999999))

    def test_live_owner_is_not_reclaimed(self):
        with tempfile.TemporaryDirectory() as td:
            row = mission.create(td, "task", max_attempts=1)
            mid = row["id"]
            mission.update(td, mid, status="running", owner_pid=os.getpid(),
                           updated=time.time())
            got = mission._claim_next_unlocked(td)
            self.assertIsNone(got)
            self.assertEqual(mission.get(td, mid)["status"], "running")

    def test_dead_owner_is_recovered_and_claimed(self):
        with tempfile.TemporaryDirectory() as td:
            row = mission.create(td, "task", max_attempts=1)
            mid = row["id"]
            mission.update(td, mid, status="running", owner_pid=99999999,
                           updated=time.time())
            got = mission._claim_next_unlocked(td)
            self.assertIsNotNone(got)
            self.assertEqual(got["id"], mid)
            self.assertEqual(int(got.get("owner_pid") or 0), os.getpid())


if __name__ == "__main__":
    unittest.main()
