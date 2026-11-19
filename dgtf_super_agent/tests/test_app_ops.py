# -*- coding: utf-8 -*-
"""App 操作注册表：全页面覆盖 + 白名单 + 候选裁剪。"""
from __future__ import annotations

import unittest
from pathlib import Path

from dgtf_super_agent.src.dgtf_arch import app_ops
from dgtf_super_agent.src.dgtf_arch.app_tools import validate_tool_call


class TestAppOps(unittest.TestCase):
    def test_all_sheet_pages_registered(self):
        html = Path("dgtf_app/static/index.html").read_text(encoding="utf-8")
        ids = set()
        for line in html.splitlines():
            if 'sheet-page' in line and 'id="' in line:
                for part in line.split('id="')[1:]:
                    ids.add(part.split('"', 1)[0])
        missing = sorted(ids - set(app_ops.VIEWS))
        self.assertEqual(missing, [])

    def test_open_all_views(self):
        for vid in app_ops.VIEWS:
            r = validate_tool_call("open_view", {"view": vid})
            self.assertTrue(r.get("ok"), vid)
            self.assertEqual(r["action"]["target"], vid)

    def test_operation_guard(self):
        ok = validate_tool_call("app_operation", {"operation": "backup_list"})
        self.assertTrue(ok.get("ok"))
        bad = validate_tool_call("app_operation", {"operation": "rm_rf"})
        self.assertFalse(bad.get("ok"))
        missing = validate_tool_call("app_operation",
                                     {"operation": "backup_verify", "args": {}})
        self.assertFalse(missing.get("ok"))

    def test_read_path_allowlist(self):
        reg = app_ops.ToolRegistry()
        self.assertTrue(reg.validate_read("/api/status"))
        self.assertFalse(reg.validate_read("/api/app/shutdown"))

    def test_candidates_narrow(self):
        reg = app_ops.ToolRegistry()
        rows = reg.candidates("打开备份恢复")
        self.assertTrue(rows)
        self.assertLessEqual(len(rows), 8)

    def test_tool_schema_covers_views(self):
        tools = app_ops.openai_tools()
        views = [t for t in tools if t["function"]["name"] == "open_view"]
        self.assertEqual(set(views[0]["function"]["parameters"]["properties"]["view"]["enum"]),
                         set(app_ops.VIEWS))

    def test_high_risk_requires_confirm(self):
        r = validate_tool_call("app_operation", {
            "operation": "backup_restore",
            "args": {"name": "x", "password": "p", "confirm": "RESTORE"}})
        self.assertTrue(r.get("ok"))
        self.assertTrue(r["action"].get("confirm"))
        self.assertEqual(r["action"].get("risk"), "critical")

    def test_app_read_whitelist(self):
        from dgtf_super_agent.src.dgtf_arch.app_tools import validate_tool_call
        r = validate_tool_call("app_read", {"path": "/api/agent/status"})
        self.assertTrue(r.get("ok"))
        self.assertEqual(r["action"]["name"], "app_read")
        bad = validate_tool_call("app_read", {"path": "/api/app/shutdown"})
        self.assertFalse(bad.get("ok"))
        bad2 = validate_tool_call("app_read", {"path": "/etc/passwd"})
        self.assertFalse(bad2.get("ok"))
        med = validate_tool_call("app_read", {"path": "/api/agent/sessions"})
        self.assertTrue(med.get("ok"))
        self.assertEqual(med["action"].get("risk"), "medium")
        bad3 = validate_tool_call("app_read", {"path": "/api/users"})
        self.assertFalse(bad3.get("ok"))
        bad4 = validate_tool_call("app_read", {"path": "/api/agent/status?token=x"})
        self.assertFalse(bad4.get("ok"))


if __name__ == "__main__":
    unittest.main()
