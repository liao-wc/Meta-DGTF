# -*- coding: utf-8 -*-
"""SA 对话上下文：档案/能力/产出回执的单元测试。"""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix='sa_chat_ctx_'))
os.environ['SA_CHAT_PROFILE'] = str(_TMP / 'profile.json')

from dgtf_super_agent.src.dgtf_arch import chat_context as cc
import dgtf_engine.sa.chat_context as _engine_cc

_engine_cc.PROFILE = _TMP / 'profile.json'
cc.PROFILE = _engine_cc.PROFILE


class TestProfile(unittest.TestCase):
    def setUp(self):
        cc.PROFILE.unlink(missing_ok=True)

    def test_observe_statement(self):
        self.assertEqual(cc.observe('我叫小周，记一下').get('name'), '小周')
        self.assertIn('小周', cc.profile_block())

    def test_question_not_a_name(self):
        cc.observe('我叫小周')
        cc.observe('我叫什么名字？')
        self.assertIn('小周', cc.profile_block())

    def test_call_me(self):
        cc.observe('叫我阿周就行')
        self.assertIn('阿周', cc.profile_block())


class TestCapabilities(unittest.TestCase):
    def test_capability_query(self):
        self.assertTrue(cc.is_capability_query('你能做什么？'))
        self.assertFalse(cc.is_capability_query('帮我写个脚本'))

    def test_capability_prompt_real_tools(self):
        p = cc.capability_prompt('你能做什么')
        self.assertIn('文件与代码', p)
        self.assertIn('网页与浏览器', p)
        self.assertIn('视觉与桌面', p)
        self.assertIn('目标与记忆', p)
        self.assertIn('不要编造', p)


class TestArtifacts(unittest.TestCase):
    def test_adds_path(self):
        obs = [{'tool': 'write_file',
                'result': {'ok': True, 'path': 'tmp/a.txt'}}]
        out = cc.augment_with_artifacts('写好了', obs)
        self.assertIn('产出：tmp/a.txt', out)

    def test_no_duplicate(self):
        obs = [{'tool': 'write_file', 'result': {'path': 'tmp/a.txt'}}]
        out = cc.augment_with_artifacts('已写入 tmp/a.txt', obs)
        self.assertEqual(out.count('tmp/a.txt'), 1)

    def test_no_artifacts(self):
        self.assertEqual(cc.augment_with_artifacts('聊天', []), '聊天')


if __name__ == '__main__':
    unittest.main()


class TestCapabilityCard(unittest.TestCase):
    def test_answer_is_real_and_bounded(self):
        a = cc.capability_answer()
        self.assertIn("真实工具", a)
        self.assertIn("文件与代码", a)
        self.assertIn("网页与浏览器", a)
        self.assertIn("还不会的", a)


class TestHonestyGuard(unittest.TestCase):
    def test_delete_claim_rewritten(self):
        out = cc.unsafe_claim_guard('删除 a.txt', '已删除 a.txt 文件。')
        self.assertIn('确认删除', out)

    def test_normal_answer_kept(self):
        self.assertEqual(cc.unsafe_claim_guard('你好', '你好呀'), '你好呀')


class TestFinalizeAnswer(unittest.TestCase):
    def test_delete_claim_guarded(self):
        out = cc.finalize_answer('删除 a.txt', '已删除 a.txt 文件。')
        self.assertIn('确认删除', out)

    def test_artifacts_appended(self):
        obs = [{'tool': 'write_file',
                'result': {'ok': True, 'path': 'dgtf_memory/evals/work/x.txt'}}]
        out = cc.finalize_answer('写个文件', '写好了。', obs)
        self.assertIn('x.txt', out)

