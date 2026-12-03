# -*- coding: utf-8 -*-
import datetime as dt
import unittest

from dgtf_engine.sa.time_context import context, line, prompt_block


class TestTimeContext(unittest.TestCase):
    def test_injected_timezone(self):
        tz = dt.timezone(dt.timedelta(hours=8))
        now = dt.datetime(2026, 11, 19, 9, 30, 5, tzinfo=tz)
        c = context(now)
        self.assertEqual(c["date"], "2026-11-19")
        self.assertEqual(c["time"], "09:30:05")
        self.assertEqual(c["weekday"], "周四")
        self.assertEqual(c["utc_offset"], "+08:00")
        self.assertEqual(c["iso"], "2026-11-19T09:30:05+08:00")

    def test_negative_offset_and_line(self):
        tz = dt.timezone(dt.timedelta(hours=-5))
        now = dt.datetime(2026, 1, 4, 23, 59, 0, tzinfo=tz)
        c = context(now)
        self.assertEqual(c["weekday"], "周日")
        self.assertEqual(c["utc_offset"], "-05:00")
        s = line(now)
        self.assertIn("当前时间：2026-01-04 23:59:00", s)
        self.assertIn("UTC-05:00", s)
        self.assertTrue(prompt_block(now).startswith("[时间上下文]"))

    def test_timestamp_input(self):
        now = dt.datetime(2026, 11, 19, 9, 30, tzinfo=dt.timezone.utc)
        c = context(now.timestamp())
        self.assertEqual(c["date"], "2026-11-19")


if __name__ == "__main__":
    unittest.main()
