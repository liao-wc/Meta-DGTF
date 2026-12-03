# -*- coding: utf-8 -*-
import unittest
from dgtf_engine.sa import win32_ops as w


class TestWin32Ops(unittest.TestCase):
    def test_list_windows(self):
        rows = w.list_windows(20)
        self.assertTrue(rows)
        self.assertTrue(all("hwnd" in r and "title" in r for r in rows))

    def test_cursor_roundtrip(self):
        x, y = w.cursor_pos()
        self.assertIsInstance(x, int)
        self.assertIsInstance(y, int)
        self.assertTrue(w.mouse_move(x, y).get("ok"))
        self.assertEqual(w.cursor_pos(), (x, y))

    def test_status_contract(self):
        s = w.status()
        self.assertTrue(s.get("ok"))
        self.assertIn("windows", s)


if __name__ == "__main__":
    unittest.main()
