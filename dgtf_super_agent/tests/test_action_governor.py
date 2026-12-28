# -*- coding: utf-8 -*-
import tempfile
import unittest
from pathlib import Path

from dgtf_engine.sa.arch import action_governor as ag


class TestActionGovernor(unittest.TestCase):
    def test_registry_is_closed(self):
        self.assertEqual(set(ag.TOOLS), {
            "shell", "file_read", "file_write", "file_delete", "http",
            "search", "browser", "screen_capture", "screen_ocr",
            "window_list", "window_focus", "window_close", "mouse_click",
            "mouse_move", "keyboard_type", "keyboard_hotkey", "app_launch",
            "ui_tree", "ui_click", "ui_type",
            "vision_locate", "vision_click",
            "browser_open", "browser_goto", "browser_snapshot",
            "browser_click", "browser_fill", "browser_press",
            "browser_screenshot", "browser_eval", "browser_close",
            "click_target", "record_start", "record_stop",
            "record_replay", "record_list",
            "write_run", "file_patch", "browser_flow", "mcp_call"})
        self.assertNotIn("python_exec", ag.TOOLS)

    def test_schema_rejects_wrong_type(self):
        args, errs = ag._safe_args("shell", {"command": 123, "timeout": "60"})
        self.assertTrue(errs)
        self.assertIn("command", " ".join(errs))

    def test_destructive_classification(self):
        self.assertEqual(ag.classify("shell", {"command": "rm -rf build"}, ""),
                         "destructive")
        self.assertEqual(ag.classify("shell", {"command": "echo ok"}, ""),
                         "execute")
        self.assertEqual(ag.classify("file_read", {"path": "x"}, ""), "read")
        self.assertEqual(ag.classify("file_delete", {"path": "x"}, ""),
                         "destructive")

    def test_overwrite_is_destructive(self):
        td = Path(tempfile.mkdtemp())
        p = td / "x.txt"
        p.write_text("x", encoding="utf-8")
        self.assertEqual(ag.classify("file_write", {"path": str(p), "content": "y"}, ""),
                         "destructive")
        p2 = td / "new.txt"
        self.assertEqual(ag.classify("file_write", {"path": str(p2), "content": "y"}, ""),
                         "write")

    def test_audit_chain(self):
        v = ag.verify_audit()
        self.assertIn("ok", v)
        self.assertIn("rows", v)


    def test_fast_plan_quoted_patch_with_content_word(self):
        p = ag.fast_plan("修改 tmp/x.py 的内容：把「A = 1」替换为「A = 2」")
        self.assertEqual(p["tool"], "file_patch")
        self.assertEqual(p["args"], {"path": "tmp/x.py", "old": "A = 1",
                                     "new": "A = 2"})

    def test_fast_plan_self_mcp(self):
        p = ag.fast_plan("帮我调用 MCP 工具 sa-meta-dgtf.sa_file_read 参数 "
                         "{\"path\":\"docs/x.md\"}")
        self.assertEqual(p["tool"], "mcp_call")
        self.assertEqual(p["args"]["server"], "sa-meta-dgtf")
        self.assertEqual(p["args"]["tool"], "sa_file_read")

    def test_mcp_call_risk_read_only(self):
        self.assertEqual(ag.classify("mcp_call", {
            "server": "sa-desktop", "tool": "desktop_windows"}, ""), "read")
        self.assertEqual(ag.classify("mcp_call", {
            "server": "sa-meta-dgtf", "tool": "sa_file_read"}, ""), "read")

    def test_mcp_call_risk_shell(self):
        self.assertEqual(ag.classify("mcp_call", {
            "server": "sa-desktop", "tool": "desktop_shell",
            "arguments": {"command": "curl.exe -I https://example.com"}},
            ""), "execute")
        self.assertEqual(ag.classify("mcp_call", {
            "server": "sa-desktop", "tool": "desktop_shell",
            "arguments": {"command": "rm -rf tmp/x"}}, ""), "destructive")

    def test_fast_plan_policy_prefixed_read(self):
        task = ("目标说明：读取 docs/reports/SA_FINAL_ACCEPTANCE_20261129.md "
                "的版本信息\n\n成功标准：实际完成并有证据")
        p = ag.fast_plan(task)
        self.assertEqual(p["tool"], "file_read")
        self.assertEqual(p["args"]["path"],
                         "docs/reports/SA_FINAL_ACCEPTANCE_20261129.md")

    def test_split_task_steps(self):
        steps = ag.split_task_steps("运行命令：echo A，然后运行命令：echo B")
        self.assertEqual(len(steps), 2)
        self.assertIn("echo A", steps[0])
        self.assertIn("echo B", steps[1])
        self.assertEqual(ag.split_task_steps("读取 docs/a.md 并总结"), [])

    def test_playbook_gate_rejects_incomplete_args(self):
        ok, errs, rule = ag._playbook_validate({
            "tool": "mcp_call",
            "args": {"server": "sa-desktop", "tool": "desktop_ui_get_text",
                     "arguments": {}}})
        self.assertFalse(ok)
        self.assertTrue(errs)
        ok2, errs2, rule2 = ag._playbook_validate({
            "tool": "mcp_call",
            "args": {"server": "sa-desktop", "tool": "desktop_run",
                     "arguments": {"command": "echo ok"}}})
        self.assertTrue(ok2)
        self.assertEqual(rule2, "desktop_run")

    def test_tool_playbook_loaded(self):
        hint = ag._tool_playbook_hint()
        self.assertIn("desktop_run", hint)
        self.assertIn("desktop_ui_tree", hint)
        self.assertIn("desktop_office", hint)

    def test_planner_repair_retry(self):
        from unittest import mock
        first = (None, "planner_empty")
        second = ({"tool": "shell",
                   "args": {"command": "echo REPAIR_TEST_OK",
                            "timeout": 10},
                   "arm": "local"}, "")
        with mock.patch.object(ag, "plan_action",
                               side_effect=[first, second]) as mocked:
            r = ag.handle("帮我整理这个复杂问题",
                          {"permission": "danger-full-access",
                           "root": ".", "session_id": "repair-test"})
        self.assertIsNotNone(r)
        self.assertTrue(r.get("ok"))
        self.assertGreaterEqual(mocked.call_count, 2)

    def test_transient_cloud_error_detection(self):
        # ★ SA V0.15.3：2026-12-21 决策 402 余额不足是永久错误，不重试；
        #   限流/临时故障才退避重试。判据随实现更新（原期待 402 True 已过时）。
        self.assertFalse(ag._is_transient_cloud_error(
            Exception("HTTP Error 402: Payment Required")))
        self.assertTrue(ag._is_transient_cloud_error(RuntimeError("429 rate limit")))
        self.assertFalse(ag._is_transient_cloud_error(RuntimeError("bad args")))

    def test_air_spin_detection(self):
        self.assertTrue(ag.is_air_spin_text("验证证据先行重试：失败层1"))
        self.assertTrue(ag.is_air_spin_text("重试提示：上轮失败"))
        self.assertFalse(ag.is_air_spin_text("验证证据先行重试：运行 pytest"))
        self.assertFalse(ag.is_air_spin_text("读取 docs/x.md"))

    def test_fast_plan_unquoted_patch(self):
        p = ag.fast_plan("修改 tmp/a.txt 的内容：把 A 改成 B，并确认结果")
        self.assertEqual(p["tool"], "file_patch")
        self.assertEqual(p["args"], {"path": "tmp/a.txt", "old": "A",
                                     "new": "B"})

    def test_fast_plan_mcp_call(self):
        p = ag.fast_plan("调用 MCP 工具 sa-desktop.desktop_windows")
        self.assertEqual(p["tool"], "mcp_call")
        self.assertEqual(p["args"]["server"], "sa-desktop")
        self.assertEqual(p["args"]["tool"], "desktop_windows")

    def test_fast_plan_browser_flow(self):
        p = ag.fast_plan("打开 file:///tmp/x.html，填写 #name 为 SA，"
                        "点击 #go，并返回结果")
        self.assertEqual(p["tool"], "browser_flow")
        self.assertEqual(p["args"]["fill_selector"], "#name")
        self.assertEqual(p["args"]["click_selector"], "#go")

    def test_fast_plan_common_actions(self):
        p = ag.fast_plan("帮我创建一个文件 tmp/a.txt，内容写 OK")
        self.assertEqual(p["tool"], "file_write")
        self.assertEqual(p["args"]["path"], "tmp/a.txt")
        p = ag.fast_plan("读取文件 tmp/a.txt")
        self.assertEqual(p["tool"], "file_read")
        p = ag.fast_plan("帮我执行 echo X 并告诉我输出")
        self.assertEqual(p["tool"], "shell")
        self.assertEqual(p["args"]["command"], "echo X")
        p = ag.fast_plan("删除文件 tmp/a.txt")
        self.assertEqual(p["tool"], "file_delete")


if __name__ == "__main__":
    unittest.main()
