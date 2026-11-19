# -*- coding: utf-8 -*-
"""登录脚本判据：把"窗口秒退不等于登录成功"固化下来。

只检查脚本内容与结构，不启动 CLI、不做账号认证。
"""
from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


class TestWorkBuddyLoginScripts(unittest.TestCase):
    def test_login_script_exists_and_has_guard(self):
        p = ROOT / "login_workbuddy.cmd"
        self.assertTrue(p.is_file(), "缺 login_workbuddy.cmd")
        t = p.read_text(encoding="utf-8", errors="replace")
        self.assertIn("/login", t)
        self.assertIn("DGTF_CODEBUDDY_EXE", t)
        self.assertIn("DGTF_NODE_EXE", t)
        # ★ 关键判据：脚本必须在 TUI 退出后自检，不能"双击完就当成功"
        self.assertIn("Verifying login state", t,
                      "登录脚本必须在 TUI 退出后自检，否则秒退会被误当成功")
        self.assertIn("Authentication required", t,
                      "必须告诉用户看到该字样等于没登录")

    def test_check_script_exists(self):
        p = ROOT / "check_workbuddy_login.cmd"
        self.assertTrue(p.is_file(), "缺 check_workbuddy_login.cmd")
        t = p.read_text(encoding="utf-8", errors="replace")
        self.assertIn("Authentication required", t)
        self.assertIn("/login", t)
        self.assertIn("reply OK", t)

    def test_cli_entry_falls_back_to_lite_mjs(self):
        """bin/codebuddy 的 dist 依赖缺失时必须回退到可用入口。"""
        from dgtf_super_agent.src import backend_impls as bi
        entry = bi.codebuddy_entry()
        self.assertTrue(entry.is_file(), "CLI 入口必须存在")
        # 当前安装状态下应落到能跑的 lite bundle
        self.assertTrue(entry.name.endswith(".mjs") or entry.name == "codebuddy",
                        str(entry))
        cmd = bi.codebuddy_cmd()
        self.assertEqual(len(cmd), 2)
        self.assertTrue(cmd[1].endswith(str(entry)))

    def test_cli_probe_is_the_authority(self):
        """2026-11-18 更新：登录态权威改为本地 CLI JWT（零成本，不真跑 CLI）。
        脚本输出仍不能当判据；调度层只看 probe_wb_login 的缓存结构。
        真跑「只回复 OK」已废弃——它是计费调用，见 test_zerocost_login_probe。
        """
        from dgtf_super_agent.src.backend_impls import (WorkBuddyChatBackend,
                                                        wb_login_state)
        # 不真跑 CLI：只确认判据入口存在且返回结构与缓存一致
        self.assertTrue(hasattr(WorkBuddyChatBackend, "_call"))
        st = wb_login_state()
        for k in ("at", "ok", "why", "busy"):
            self.assertIn(k, st)

    def test_desktop_login_does_not_imply_cli_login(self):
        """桌面端已登录 ≠ CLI 可用。

        实测（2026-11-16）：CLI 日志显示 hasSession=true、认到当前账号，
        但 FileAuthenticationStorage 报 credential-fields missing-key
        role=cbc、hasAccessToken=false、AuthRefresh 401 后清空 user。
        因此桌面端能对话不代表 workbuddy_chat/tools 可用，调度层必须按
        CLI 自己的探测结果判断，不能凭"桌面端已登录"放行。
        """
        import dgtf_super_agent.src.backend_impls as bi
        old = dict(bi._WB_LOGIN)
        try:
            bi._WB_LOGIN.update({"at": 1.0, "ok": False,
                                 "why": "CLI token 过期（桌面端登录不算）"})
            for b in (bi.WorkBuddyChatBackend(), bi.WorkBuddyToolsBackend()):
                ok, why = b.available({})
                self.assertFalse(ok)
                self.assertIn("CLI", why)
        finally:
            bi._WB_LOGIN.clear()
            bi._WB_LOGIN.update(old)


if __name__ == "__main__":
    unittest.main()
