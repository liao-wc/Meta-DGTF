#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""零成本登录态探测判据（2026-11-18）。

背景：probe_wb_login 原来每 5 分钟真跑 `codebuddy -p`「只回复 OK」探登录态，
是一条计费调用（glm-5.3-flash，约 0.37/次），App 常开就一直扣。现改为只读
本地 CLI auth 文件的 JWT + exp 判定。

本判据锁三件事：
1. 真实入口：probe_wb_login(force=True) 期间 subprocess.run / _call 调用数 == 0；
2. 有牙自检：把实现换成会真跑的变异体后，上面的 spy 必须抓到 >0 次调用
   （否则说明 spy 是恒绿，判据无效）；
3. 源码结构（走 AST）：probe_wb_login / _wb_local_login_state / probe_login
   三个函数体内不得出现 _call / subprocess / codebuddy 调用节点。
另附 token 三态（有效 / 过期 / 缺失）判定，确保不是"无条件 ok"的恒绿实现。

退出码：0 = 全过；1 = 有 FAIL。
"""
from __future__ import annotations

import ast
import base64
import json
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _mk_jwt(exp: int) -> str:
    def b64(o):
        return base64.urlsafe_b64encode(
            json.dumps(o).encode("utf-8")).decode("ascii").rstrip("=")
    return b64({"alg": "none"}) + "." + b64({"exp": exp}) + ".sig"


class TestZeroCostLoginProbe(unittest.TestCase):
    def setUp(self):
        import dgtf_engine.sa.backend_impls as bi
        self.bi = bi
        self._saved = dict(bi._WB_LOGIN)

    def tearDown(self):
        self.bi._WB_LOGIN.clear()
        self.bi._WB_LOGIN.update(self._saved)

    def test_probe_makes_zero_billed_calls(self):
        """真实入口：force 探测期间不得发任何子进程 / _call。"""
        from unittest import mock
        bi = self.bi
        calls = []

        def spy(*a, **k):
            calls.append(1)
            return (True, "OK")

        with mock.patch.object(bi.subprocess, "run", side_effect=spy), \
             mock.patch.object(bi.WorkBuddyChatBackend, "_call", side_effect=spy):
            st = bi.probe_wb_login(force=True, timeout_s=5)
        self.assertEqual(len(calls), 0,
                         "探测期间发生了 %d 次计费调用（子进程 / _call）" % len(calls))
        for k in ("at", "ok", "why", "busy"):
            self.assertIn(k, st, "返回结构字段缺失：%s" % k)

    def test_spy_has_teeth_mutant(self):
        """变异体：把实现换回真跑，spy 必须抓到 >0 —— 证明上条判据有牙。"""
        from unittest import mock
        bi = self.bi
        calls = []

        def spy(*a, **k):
            calls.append(1)
            return (True, "OK")

        def mutant():  # 故意模拟"旧实现"：探测里真跑一次 CLI
            bi.WorkBuddyChatBackend(timeout_s=5)._call("只回复 OK")
            return {"ok": True, "why": "mutant"}

        with mock.patch.object(bi, "_wb_local_login_state", side_effect=mutant), \
             mock.patch.object(bi.WorkBuddyChatBackend, "_call", side_effect=spy):
            bi.probe_wb_login(force=True, timeout_s=5)
        self.assertGreater(len(calls), 0,
                           "spy 没抓到变异体的真跑调用 —— 零子进程判据是恒绿，作废")

    def test_source_ast_no_billing_call(self):
        """AST：三个探测函数体内不出现 _call / subprocess / codebuddy 调用。"""
        src = (ROOT / "dgtf_super_agent" / "src" / "backend_impls.py").read_text(
            encoding="utf-8", errors="replace")
        tree = ast.parse(src)
        wanted = {"probe_wb_login", "_wb_local_login_state", "probe_login"}
        funcs = [n for n in ast.walk(tree)
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                 and n.name in wanted]
        self.assertEqual({f.name for f in funcs}, wanted,
                         "未找到全部探测函数，判据范围不全：%s" % [f.name for f in funcs])
        bad = []
        for fn in funcs:
            for node in ast.walk(fn):
                if not isinstance(node, ast.Call):
                    continue
                f = node.func
                name = f.attr if isinstance(f, ast.Attribute) else (
                    f.id if isinstance(f, ast.Name) else "")
                low = name.lower()
                if low == "_call" or "subprocess" in low or "codebuddy" in low:
                    bad.append("%s:%d %s(" % (fn.name, node.lineno, name))
        self.assertEqual(bad, [], "探测函数体内仍有计费调用节点：%s" % bad)

    def test_token_three_states(self):
        """token 三态：有效 / 过期 / 缺失，必须分别判 ok / 未登录 / 过期。"""
        from unittest import mock
        bi = self.bi
        valid = _mk_jwt(int(time.time()) + 3600)
        expired = _mk_jwt(int(time.time()) - 10)
        with mock.patch.object(bi, "_wb_auth_token", return_value=valid):
            st = bi._wb_local_login_state()
        self.assertTrue(st["ok"], "有效未过期 token 应判有凭证：%s" % st)
        with mock.patch.object(bi, "_wb_auth_token", return_value=""):
            st = bi._wb_local_login_state()
        self.assertFalse(st["ok"])
        self.assertIn("未登录", st["why"])
        with mock.patch.object(bi, "_wb_auth_token", return_value=expired):
            st = bi._wb_local_login_state()
        self.assertFalse(st["ok"])
        self.assertIn("过期", st["why"])


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(TestZeroCostLoginProbe))
    print("PASS %d / FAIL %d" % (result.testsRun - len(result.errors)
                                 - len(result.failures),
                                 len(result.errors) + len(result.failures)))
    sys.exit(0 if result.wasSuccessful() else 1)
