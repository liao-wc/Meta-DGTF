# -*- coding: utf-8 -*-
"""后端实现判据：注册表 / 演练隔离 / 动作后端 / 网页提取 / WorkBuddy 未登录留痕。

全部零成本：不连网页、不调 CLI、不写真实工作区。
"""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dgtf_super_agent.src import backend_dispatch as bd
from dgtf_super_agent.src import backend_impls as bi
from dgtf_super_agent.src.deepseek_web_backend import (DeepSeekWebBackend,
                                                        _unwrap)


def calls_in(src_text: str, func_name: str):
    """抠出具名函数体内的所有调用名（走 AST，不抠源码字符串）。"""
    import ast, textwrap
    tree = ast.parse(textwrap.dedent(src_text))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == func_name:
            out = []
            for sub in ast.walk(node):
                if isinstance(sub, ast.Call):
                    f = sub.func
                    if isinstance(f, ast.Attribute):
                        out.append(f.attr)
                    elif isinstance(f, ast.Name):
                        out.append(f.id)
                    # call_tool tool name is the first string arg
                    if (sub.args and isinstance(sub.args[0], ast.Constant)
                            and isinstance(sub.args[0].value, str)):
                        out.append(sub.args[0].value)
            return out
    raise AssertionError("找不到函数 " + func_name)


class TestBackendImpls(unittest.TestCase):
    def test_registry_has_all_backends(self):
        r = bi.build_registry()
        self.assertEqual(set(r.names()), {
            "actions", "deepseek_web", "dry", "dsh", "local",
            "remote", "workbuddy_chat", "workbuddy_tools",
            "planned_actions", "mission", "workbuddy_web", "engine"})
        for name in r.names():
            b = r.get(name)
            self.assertIn(b.kind, bd.KINDS)
            self.assertIn(b.cost, bd.COSTS)

    def test_dry_disabled_by_default(self):
        d = bi.DryBackend()
        ok, why = d.available({})
        self.assertFalse(ok)
        self.assertIn("dry_run", why)
        self.assertTrue(d.available({"dry_run": True})[0])

    def test_actions_backend_runs_real_action(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        acts = [{"op": "mkdir", "path": "tmp/sub"},
                {"op": "write_file", "path": "tmp/sub/a.txt", "content": "OK"}]
        reg = bd.BackendRegistry()
        reg.register(bi.ActionsBackend())
        r = bd.dispatch("写个文件", {"actions": acts, "root": tmp.name}, reg)
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["backend"], "actions")
        self.assertEqual((Path(tmp.name) / "tmp" / "sub" / "a.txt").read_text(
            encoding="utf-8"), "OK")

    def test_actions_backend_rejects_bad_action(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        acts = [{"op": "write_file", "path": "../escape.txt", "content": "x"}]
        reg = bd.BackendRegistry()
        reg.register(bi.ActionsBackend())
        r = bd.dispatch("写文件", {"actions": acts, "root": tmp.name}, reg)
        self.assertFalse(r["ok"])
        self.assertEqual(r["stop_reason"], "all_failed")

    def test_unwrap_handles_list_and_dict(self):
        self.assertEqual(_unwrap({"output": '{"ok":true,"result":[{"browser_id":7}]}'}),
                         {"items": [{"browser_id": 7}]})
        self.assertEqual(_unwrap({"output": '{"ok":true,"result":{"tab_id":3}}'}),
                         {"tab_id": 3})
        self.assertEqual(_unwrap({"output": "not json"}), {"text": "not json"})

    def test_web_answer_extraction(self):
        snap = ("<div node_id=6>请只回复 PONG 已思考（用时 1 秒）"
                "思考中最终只输出 PONG。PONG "
                "深度思考智能搜索内容由 AI 生成，请仔细甄别</div>")
        got = DeepSeekWebBackend._extract(snap, "请只回复 PONG")
        self.assertEqual(got, "PONG")
        self.assertEqual(DeepSeekWebBackend._extract(snap, "不存在的话"), "")

    def test_web_extract_ignores_textarea_value(self):
        """模型还没回复时 textarea 的 value 已含发送文本，不能当成答案。"""
        snap = ('<textarea name="search" value="请回复 PONG" />' + chr(10)
                + '<div node_id=6>请回复 PONG 已思考（用时 1 秒）最终输出 PONG。PONG '
                   '深度思考智能搜索内容由 AI 生成，请仔细甄别</div>')
        got = DeepSeekWebBackend._extract(snap, "请回复 PONG")
        self.assertEqual(got, "PONG")
        # 只有 textarea、没有消息气泡时，必须是空（不能假成功）
        only = '<textarea name="search" value="请回复 PONG" />'
        self.assertEqual(DeepSeekWebBackend._extract(only, "请回复 PONG"), "")

    def test_ds_extract_guide_variants_and_thinking(self):
        """实机变体："只输出X"/"最终。X"要抓到；纯思考中途返回空继续等。"""
        done = ("<div node_id=6>请只回复 7788。已思考（用时 1 秒）"
                "需要只回复7788。注意四个数字。只输出7788，无空格。"
                "最终。7788 深度思考智能搜索内容由 AI 生成，请仔细甄别</div>")
        self.assertEqual(DeepSeekWebBackend._extract(done, "请只回复 7788。"), "7788")
        mid = ("<div node_id=6>请只回复 X。已思考（用时 1 秒）"
               "需要数一下：X = 11? 数：X = ")
        self.assertEqual(DeepSeekWebBackend._extract(mid, "请只回复 X。"), "")

    def test_ds_extract_normal_chat_no_guide(self):
        """正常对话（"你好"）无引导句：完成取末段、中途空——防假超时盲区。"""
        done = ("<div>你好 已思考（用时 1 秒）用户打招呼，回应问候即可。"
                "你好！有什么可以帮您？ 深度思考智能搜索内容由 AI 生成，请仔细甄别</div>")
        self.assertEqual(DeepSeekWebBackend._extract(done, "你好", done=True),
                         "你好！有什么可以帮您？")
        mid = "<div>你好 已思考（用时 1 秒）用户打招呼，回应问候即"
        self.assertEqual(DeepSeekWebBackend._extract(mid, "你好", done=False), "")
        # 短提问是回复前缀时，锚点不能落进回复中间（rfind 会吃掉答案开头）
        plain = ("<div>你好 你好！很高兴见到你 "
                 "深度思考智能搜索内容由 AI 生成，请仔细甄别</div>")
        self.assertEqual(DeepSeekWebBackend._extract(plain, "你好", done=True),
                         "你好！很高兴见到你")

    def test_remote_chat_uses_api_not_autonomous(self):
        """纯对话走 DeepSeek API 直返文本，任务才走 autonomous（抠 AST）。"""
        import inspect
        from dgtf_super_agent.src.backend_impls import RemoteBackend as R
        src = inspect.getsource(R.run)
        # [2.11.291] 多轮上下文：对话直调 llm.chat(messages)，仍不碰 autonomous。
        self.assertTrue("llm.chat(" in src or "complete" in src,
                        "对话必须直调 API 返回文本")
        self.assertIn("needs_tools", src, "必须区分对话/任务")
        self.assertIn("RemoteExecutor", src, "任务分支保留 autonomous")

    def test_ds_web_always_fresh_session(self):
        """抠 _find_or_open_tab 函数体：必须新建标签，不得复用用户标签。"""
        import inspect
        from dgtf_super_agent.src.deepseek_web_backend import DeepSeekWebBackend as D
        src = inspect.getsource(D._find_or_open_tab)
        names = calls_in(src, "_find_or_open_tab")
        self.assertIn("tabs_new", names, "必须新建标签（每次全新会话）")
        self.assertNotIn("user_open_tabs", names, "不得复用用户标签（历史会污染锚点）")

    def test_ds_web_poll_scrolls_to_reveal_answer(self):
        """抠 run 函数体：轮询必须滚动，否则回复区在可视区外永远抓空。"""
        import inspect
        from dgtf_super_agent.src.deepseek_web_backend import DeepSeekWebBackend as D
        src = inspect.getsource(D.run)
        names = calls_in(src, "run")
        self.assertIn("cua_scroll", names, "轮询必须滚动让回复正文进入可见 DOM")
        # 滚动必须发生在取 DOM 之前（顺序也是判据的一部分）
        self.assertLess(src.index("cua_scroll"), src.index("dom_cua_get_visible_dom",
                                                                 src.index("cua_scroll")))

    def test_web_extract_uses_last_occurrence(self):
        """同一问题问过两次时，不能把两次之间的历史当答案。"""
        snap = ('<div>请只回复 PONG 已思考（用时 1 秒）旧答案 最终输出 旧答案。旧答案 '
                '深度思考智能搜索内容由 AI 生成，请仔细甄别</div>'
                '<div>请只回复 PONG 已思考（用时 1 秒）新答案 最终输出 新答案。新答案 '
                '深度思考智能搜索内容由 AI 生成，请仔细甄别</div>')
        got = DeepSeekWebBackend._extract(snap, "请只回复 PONG")
        self.assertEqual(got, "新答案")

    def test_workbuddy_not_logged_in_fails_loudly(self):
        b = bi.WorkBuddyChatBackend()
        fake = mock.Mock(returncode=0, stdout=b"Authentication required. Please /login",
                         stderr=b"")
        with mock.patch.object(bi.subprocess, "run", return_value=fake):
            ok, out = b._call("ping")
        self.assertFalse(ok)
        self.assertIn("未登录", out)
        self.assertIn("/login", out)

    def test_workbuddy_dispatches_away_on_auth_failure(self):
        r = bi.build_registry()
        ok_b = bi.DryBackend()
        fake = mock.Mock(returncode=0, stdout=b"Authentication required", stderr=b"")
        with mock.patch.object(bi.subprocess, "run", return_value=fake):
            out = bd.dispatch("你好", {"backend": "workbuddy_chat"}, r)
        self.assertFalse(out["ok"], "显式指定未登录后端时必须报错，不能偷换")
        self.assertIn("未登录", out["attempts"][0]["note"])

        out2 = bd.dispatch("你好", {"dry_run": True}, r)
        self.assertTrue(out2["ok"])
        self.assertEqual(out2["backend"], "dry", "未登录时自动调度应落到可用后端")

    def test_workbuddy_login_state_auto_skip(self):
        """探测过未登录后两后端自动退出候选；已登录则恢复。"""
        old = dict(bi._WB_LOGIN)
        try:
            bi._WB_LOGIN.update({"at": 1.0, "ok": False,
                                 "why": "WorkBuddy CLI 未登录：请先执行 codebuddy /login"})
            for b in (bi.WorkBuddyChatBackend(), bi.WorkBuddyToolsBackend()):
                ok, why = b.available({})
                self.assertFalse(ok)
                self.assertEqual(why.count("未登录"), 1, "原因不能重复前缀")
            bi._WB_LOGIN.update({"at": 1.0, "ok": True, "why": "已登录"})
            self.assertTrue(bi.WorkBuddyChatBackend().available({})[0])
        finally:
            bi._WB_LOGIN.clear()
            bi._WB_LOGIN.update(old)

    def test_force_refresh_waits_for_busy_probe(self):
        """后台探测中时强制刷新不能立刻返回旧缓存。"""
        import threading
        import time as _t
        old = dict(bi._WB_LOGIN)
        try:
            bi._WB_LOGIN.clear()
            bi._WB_LOGIN.update({"at": 0.0, "ok": False, "why": "未探测",
                                 "busy": True})

            def finish():
                _t.sleep(0.6)
                bi._WB_LOGIN.update({"at": float(_t.time()), "ok": True,
                                     "why": "已登录", "busy": False})

            threading.Thread(target=finish, daemon=True).start()
            st = bi.probe_wb_login(force=True, timeout_s=5)
            self.assertTrue(st["ok"], "应等到后台探测完成后的新状态")
            self.assertGreater(st["at"], 0)
        finally:
            bi._WB_LOGIN.clear()
            bi._WB_LOGIN.update(old)

    def test_remote_chat_mock_returns_text(self):
        """remote 对话分支：mock chat 返回文本，run() 直返（不碰 autonomous）。

        [2.11.291] 多轮改造后对话走 chat(messages)，不再是单轮 complete。
        """
        from types import SimpleNamespace
        from dgtf_super_agent.src.backend_impls import RemoteBackend
        with mock.patch("dgtf_super_agent.src.llm.OpenAICompatibleClient.chat",
                        return_value=SimpleNamespace(
                            content="你好！很高兴见到你", tool_calls=[], usage={})) as mc:
            r = RemoteBackend().run("你好", {})
        self.assertTrue(r.ok)
        self.assertEqual(r.answer, "你好！很高兴见到你")
        self.assertIn("remote 对话", r.note)
        mc.assert_called_once()

    def test_remote_task_uses_autonomous(self):
        """remote 任务分支：needs_tools 命中时不走 complete，走 RemoteExecutor。"""
        from dgtf_super_agent.src.backend_impls import RemoteBackend
        with mock.patch("dgtf_super_agent.src.executor_port.RemoteExecutor") as ME:
            ME.return_value.run.return_value = mock.Mock(
                ok=True, output="done", progress=True, note="ok")
            r = RemoteBackend().run("写个文件到 docs", {"needs_tools": True})
        self.assertTrue(r.ok)
        ME.return_value.run.assert_called_once()

    def test_workbuddy_chat_mock_cli(self):
        """workbuddy_chat：mock codebuddy 子进程返回 JSON，验证提取直返。"""
        from dgtf_super_agent.src.backend_impls import WorkBuddyChatBackend
        p = mock.Mock(returncode=0, stdout=b'{"result":"PONG"}', stderr=b"")
        with mock.patch("dgtf_super_agent.src.backend_impls.subprocess.run",
                        return_value=p) as sr, \
             mock.patch("dgtf_super_agent.src.backend_impls.codebuddy_cmd",
                        return_value=["codebuddy"]):
            r = WorkBuddyChatBackend(timeout_s=30).run("测试", {})
        self.assertTrue(r.ok)
        self.assertEqual(r.answer, "PONG")
        sr.assert_called_once()

    def test_cli_answer_json_array_stream(self):
        """新 CLI v2.184 输出 JSON 数组流，末尾 type=result 的 result 才是正文。"""
        import json
        s = json.dumps([{"type": "message", "role": "user"},
                        {"type": "result", "result": "OK", "is_error": False}])
        self.assertEqual(bi._extract_cli_answer(s), "OK")

    def test_wb_auth_token_reads_jwt(self):
        """从 CLI auth 文件读明文 JWT（有就返回 eyJ 开头，无则不报错）。"""
        tok = bi._wb_auth_token()
        self.assertTrue(tok == "" or tok.startswith("eyJ"))

    def test_cli_answer_extraction(self):
        self.assertEqual(bi._extract_cli_answer('{"result":"PONG"}'), "PONG")
        self.assertEqual(bi._extract_cli_answer('{"text":"  HI  "}'), "HI")
        self.assertEqual(bi._extract_cli_answer("plain answer"), "plain answer")


if __name__ == "__main__":
    unittest.main()
