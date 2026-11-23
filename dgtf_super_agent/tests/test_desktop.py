# -*- coding: utf-8 -*-
import unittest

from dgtf_super_agent.src.dgtf_arch import action_governor as ag
from dgtf_super_agent.src import desktop


class TestDesktopTakeover(unittest.TestCase):
    def test_tools_registered(self):
        for t in ("screen_capture", "screen_ocr", "window_list",
                  "window_focus", "window_close", "mouse_click",
                  "keyboard_type", "keyboard_hotkey", "app_launch",
                  "ui_tree", "ui_click", "ui_type",
                  "vision_locate", "vision_click",
                  "browser_open", "browser_snapshot", "browser_click",
                  "browser_fill", "browser_press", "browser_close",
                  "click_target", "record_start", "record_stop",
                  "record_replay", "record_list"):
            self.assertIn(t, ag.TOOLS)

    def test_risk(self):
        self.assertEqual(ag.classify("screen_capture", {}, ""), "read")
        self.assertEqual(ag.classify("mouse_click", {"x": 1, "y": 2}, ""),
                         "interactive")
        self.assertEqual(ag.classify("window_close", {"title": "x"}, ""),
                         "destructive")
        self.assertEqual(ag.classify("ui_tree", {}, ""), "read")
        self.assertEqual(ag.classify("ui_click", {"name": "OK"}, ""),
                         "interactive")
        self.assertEqual(ag.classify("ui_click", {"name": "删除"}, ""),
                         "destructive")
        self.assertEqual(ag.classify("vision_locate", {"target": "OK"}, ""),
                         "read")
        self.assertEqual(ag.classify("vision_click", {"target": "OK"}, ""),
                         "interactive")
        self.assertEqual(ag.classify("vision_click", {"target": "删除"}, ""),
                         "destructive")
        self.assertEqual(ag.classify("click_target", {"target": "OK"}, ""),
                         "interactive")
        self.assertEqual(ag.classify("click_target", {"target": "删除"}, ""),
                         "destructive")
        self.assertEqual(ag.classify("record_start", {}, ""), "interactive")
        self.assertEqual(ag.classify("record_list", {}, ""), "read")
        self.assertEqual(ag.classify("browser_snapshot", {}, ""), "read")
        self.assertEqual(ag.classify("browser_click", {"text": "OK"}, ""),
                         "interactive")
        self.assertEqual(ag.classify("browser_eval", {"js": "1"}, ""),
                         "execute")
        self.assertEqual(ag.classify("keyboard_hotkey",
                                     {"keys": ["alt", "f4"]}, ""),
                         "destructive")

    def test_fast_plan(self):
        self.assertEqual(ag.fast_plan("截屏")["tool"], "screen_capture")
        self.assertEqual(ag.fast_plan("列出窗口")["tool"], "window_list")
        p = ag.fast_plan("点击 100,200")
        self.assertEqual((p["tool"], p["args"]["x"], p["args"]["y"]),
                         ("mouse_click", 100, 200))
        p = ag.fast_plan("输入文字：hello world")
        self.assertEqual(p["tool"], "keyboard_type")
        p = ag.fast_plan("按下 ctrl+s")
        self.assertEqual(p["args"]["keys"], ["ctrl", "s"])
        p = ag.fast_plan("在 SA UIA Test 点击 Click Me")
        self.assertEqual((p["tool"], p["args"]["window"], p["args"]["name"]),
                         ("ui_click", "SA UIA Test", "Click Me"))
        p = ag.fast_plan("在 SA UIA Test 输入 HELLO")
        self.assertEqual((p["tool"], p["args"]["text"]),
                         ("ui_type", "HELLO"))
        p = ag.fast_plan("视觉点击 按钮 Click Me")
        self.assertEqual(p["tool"], "vision_click")
        p = ag.fast_plan("在 SA UIA Test 智能点击 Click Me")
        self.assertEqual((p["tool"], p["args"]["target"]),
                         ("click_target", "Click Me"))
        self.assertEqual(ag.fast_plan("开始录制 demo")["tool"], "record_start")
        self.assertEqual(ag.fast_plan("停止录制")["tool"], "record_stop")
        p = ag.fast_plan("用浏览器打开 https://example.com")
        self.assertEqual((p["tool"], p["args"]["url"]),
                         ("browser_open", "https://example.com"))
        self.assertEqual(ag.fast_plan("读取网页")["tool"], "browser_snapshot")

    def test_screen_size(self):
        import pyautogui
        w, h = pyautogui.size()
        self.assertGreater(w, 100)
        self.assertGreater(h, 100)


if __name__ == "__main__":
    unittest.main()
