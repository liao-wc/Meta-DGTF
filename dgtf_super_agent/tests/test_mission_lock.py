# -*- coding: utf-8 -*-
"""mission 锁与 owner 判活：防止僵尸锁/误认领。"""
from __future__ import annotations

import os
import tempfile
import time
import unittest

from dgtf_engine.sa import mission


GOAL = "Super Agent 启动自检：检查 App/DSH 守护、待办任务与最近错误，给出处理结果"


class TestSelfCheckRouting(unittest.TestCase):
    def _fail_three(self, root):
        for _ in range(3):
            row = mission.create(root, GOAL, max_attempts=1,
                                 config={"source": "guard"})
            mission.update(root, row["id"], status="failed",
                           error="audit_blocked", updated=time.time())

    def test_selfcheck_is_queued_after_failures(self):
        # 确定性执行上线后，旧失败不再阻塞新自检。
        with tempfile.TemporaryDirectory() as td:
            self._fail_three(td)
            row = mission.create(td, GOAL, max_attempts=1,
                                 config={"source": "guard"})
            self.assertEqual(row["status"], "queued")
            self.assertEqual(str(row.get("error") or ""), "")

    def test_ordinary_mission_not_affected(self):
        with tempfile.TemporaryDirectory() as td:
            row = mission.create(td, "普通任务", max_attempts=1)
            self.assertEqual(row["status"], "queued")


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
