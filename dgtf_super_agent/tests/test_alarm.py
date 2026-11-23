# -*- coding: utf-8 -*-
import unittest
from datetime import datetime

from dgtf_super_agent.src import alarm


class TestAlarm(unittest.TestCase):
    def test_parse_pm(self):
        now = datetime(2026, 1, 1, 18, 50)
        t = alarm.parse_when("下午6点55", now)
        self.assertEqual((t.hour, t.minute), (18, 55))

    def test_parse_relative_minutes(self):
        now = datetime(2026, 1, 1, 12, 0)
        t = alarm.parse_when("3分钟后提醒我", now)
        self.assertEqual(t, now.replace(minute=3))

    def test_parse_invalid(self):
        self.assertIsNone(alarm.parse_when("没有时间", datetime.now()))

    def test_status_contract(self):
        st = alarm.status()
        self.assertIn("pending", st)
        self.assertIn("items", st)


if __name__ == "__main__":
    unittest.main()
