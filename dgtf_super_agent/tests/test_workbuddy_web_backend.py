# -*- coding: utf-8 -*-
"""WorkBuddy 网页版后端判据：回复提取 + 可用性 + 注册。"""
from __future__ import annotations

import unittest

from dgtf_super_agent.src import backend_dispatch as bd
from dgtf_super_agent.src.workbuddy_web_backend import (WorkBuddyWebBackend,
                                                         extract_reply)


class TestWorkBuddyWeb(unittest.TestCase):
    def test_extract_reply_basic(self):
        snap = "\n".join([
            '<div node_id=8 role="button">会话标题</div>',
            '<div node_id=13>请只回复 WBB_WEB_OK 十个字符</div>',
            '<div node_id=14>WBB_WEB_OK</div>',
            '<div node_id=15>已完成 6s</div>',
            '<div node_id=16 role="textbox"></div>',
        ])
        self.assertEqual(extract_reply(snap, "请只回复 WBB_WEB_OK 十个字符"),
                         "WBB_WEB_OK")

    def test_extract_reply_ignores_textarea_and_noise(self):
        snap = "\n".join([
            '<textarea value="请只回复 OK" />',
            '<div node_id=13>请只回复 OK</div>',
            '<div node_id=14>思考中…… 最终答案 A 已完成 复制 点赞</div>',
        ])
        got = extract_reply(snap, "请只回复 OK")
        self.assertIn("最终答案 A", got)
        self.assertNotIn("textarea", got)

    def test_extract_reply_empty(self):
        self.assertEqual(extract_reply('<div>请只回复 OK</div>', "请只回复 OK"), "")

    def test_available(self):
        b = WorkBuddyWebBackend()
        ok, why = b.available({})
        self.assertTrue(ok, why)
        ok2, why2 = b.available({"allow_workbuddy_web": False})
        self.assertFalse(ok2)
        self.assertIn("禁用", why2)

    def test_registered_and_cost(self):
        from dgtf_super_agent.src.backend_impls import build_registry
        r = build_registry()
        self.assertIn("workbuddy_web", r.names())
        b = r.get("workbuddy_web")
        self.assertEqual(b.kind, bd.KIND_CHAT)
        self.assertEqual(b.cost, bd.COST_FREE)


if __name__ == "__main__":
    unittest.main()
