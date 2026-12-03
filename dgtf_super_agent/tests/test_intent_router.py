# -*- coding: utf-8 -*-
import unittest
from unittest import mock

from dgtf_engine.sa.arch import intent_router


class FakeLLM:
    def chat(self, msgs, **kw):
        return {"content": '{"capability_class":"tools","need_tools":true}'}


class TestIntentRouter(unittest.TestCase):
    def test_model_decides_ambiguous_action(self):
        with mock.patch.object(intent_router, "_llm", return_value=FakeLLM()):
            out = intent_router.classify("帮我把首页那个东西弄一下", {})
        self.assertEqual(out["capability_class"], "tools")
        self.assertEqual(out["source"], "model")

    def test_rule_bypasses_model_for_obvious_chat(self):
        out = intent_router.classify("你好", {})
        self.assertEqual(out["capability_class"], "answer")
        self.assertEqual(out["source"], "rule_greeting")


if __name__ == "__main__":
    unittest.main()
