# -*- coding: utf-8 -*-
"""SA V0.15.5 判据：本地 8080 35B 后端 local_llm 接入。

覆盖：
  A：注册表 / 可用性（复用 /props 探针）/ run 端点与预算 / 历史 / 异常
  B：调度链顺序与版本
"""
from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest import mock

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa import backend_impls as impls
from dgtf_engine.sa import local_llm_backend as lib


class TestLocalLLMBackend(unittest.TestCase):
    def test_registered(self):
        r = impls.build_registry()
        self.assertIn("local_llm", r.names())
        b = r.get("local_llm")
        self.assertEqual(b.kind, bd.KIND_CHAT)
        self.assertEqual(b.cost, bd.COST_LOCAL)
        self.assertEqual(b.quality, 4)
        self.assertEqual(tuple(b.capabilities), ("chat",))

    def test_available_reuses_props_probe(self):
        b = lib.LocalLLMBackend()
        with mock.patch.object(lib, "probe_server_ctx", return_value=8192) as p:
            ok, why = b.available({})
            self.assertTrue(ok, why)
            p.assert_called_once_with(lib.DEFAULT_BASE)
        with mock.patch.object(lib, "probe_server_ctx", return_value=None):
            ok, why = b.available({})
            self.assertFalse(ok)
            self.assertIn("8080", why)
        with mock.patch.object(lib, "probe_server_ctx", return_value=8192):
            ok, why = b.available({"allow_local_llm": False})
            self.assertFalse(ok)
            self.assertIn("禁用", why)

    def test_run_uses_8080_and_budget(self):
        b = lib.LocalLLMBackend()
        calls = []

        class FakeLLM:
            def __init__(self, **kw):
                calls.append(kw)

            def chat(self, msgs, **kw):
                calls.append({"msgs": msgs, "kw": kw})
                return SimpleNamespace(content="本地答案")

        with mock.patch.object(lib, "probe_server_ctx", return_value=8192), \
             mock.patch("dgtf_engine.sa.llm.OpenAICompatibleClient", FakeLLM):
            res = b.run("解释缓存", {})
        self.assertTrue(res.ok)
        self.assertEqual(res.answer, "本地答案")
        self.assertIn("qwen3.6-35b-a3b", res.note)
        init = calls[0]
        self.assertEqual(init["base_url"], "http://127.0.0.1:8080/v1")
        self.assertEqual(init["model"], "qwen3.6-35b-a3b")
        chat = calls[1]["kw"]
        self.assertLessEqual(chat["max_tokens"], 2048)
        self.assertEqual(calls[1]["msgs"][-1]["content"], "解释缓存")

    def test_history_and_truncation(self):
        b = lib.LocalLLMBackend()
        got = {}

        class FakeLLM:
            def __init__(self, **kw):
                pass

            def chat(self, msgs, **kw):
                got["msgs"] = msgs
                return SimpleNamespace(content="ok")

        with mock.patch.object(lib, "probe_server_ctx", return_value=8192), \
             mock.patch("dgtf_engine.sa.llm.OpenAICompatibleClient", FakeLLM):
            b.run("问题" * 3000,
                  {"history": [{"role": "user", "content": "上一轮" * 500},
                               {"role": "assistant", "content": "回答" * 500}]})
        msgs = got["msgs"]
        self.assertEqual(len(msgs), 3)
        self.assertEqual(msgs[-1]["role"], "user")
        self.assertLessEqual(len(msgs[-1]["content"]), 1706)
        self.assertLessEqual(sum(len(m["content"]) for m in msgs), 1706)

    def test_run_error_is_not_success(self):
        b = lib.LocalLLMBackend()
        with mock.patch.object(lib, "probe_server_ctx", return_value=8192), \
             mock.patch("dgtf_engine.sa.llm.OpenAICompatibleClient",
                        side_effect=RuntimeError("boom")):
            res = b.run("问题", {})
        self.assertFalse(res.ok)
        self.assertIn("本地 8080 失败", res.note)

    def test_plan_chat_prefers_local_llm_when_cloud_unavailable(self):
        r = impls.build_registry()
        p = bd.plan("用一句话解释缓存是什么",
                    {"exclude_backends": ["remote"]}, r)
        self.assertIn("local_llm", p["chain"])
        self.assertEqual(p["chosen"], "local_llm")


class TestVersion(unittest.TestCase):
    def test_semver(self):
        from dgtf_engine.sa.version import SEMVER, VERSION
        self.assertGreaterEqual(tuple(int(x) for x in SEMVER.split(".")), (0, 15, 5))
        self.assertRegex(VERSION, r"^V\d+\.\d+\.\d+$")


if __name__ == "__main__":
    unittest.main()
