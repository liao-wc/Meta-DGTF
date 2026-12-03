# -*- coding: utf-8 -*-
import datetime
import unittest

from dgtf_engine.sa.clock import now_line, today


class TestClock(unittest.TestCase):
    def test_today_matches_local_date(self):
        self.assertEqual(today(), datetime.datetime.now().strftime("%Y-%m-%d"))

    def test_now_line_has_time_and_date(self):
        line = now_line()
        self.assertIn("当前本地时间", line)
        self.assertIn(today(), line)
        self.assertIn(":", line)


if __name__ == "__main__":
    unittest.main()
