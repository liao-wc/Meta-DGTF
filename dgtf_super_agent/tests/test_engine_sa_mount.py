# -*- coding: utf-8 -*-
"""M0：SA 模块挂载到 Meta-DGTF 引擎侧的回归测试。"""
import unittest


class TestEngineSaMount(unittest.TestCase):
    def test_engine_params(self):
        from dgtf_engine.sa import params as ep
        desc = ep.describe()
        self.assertGreater(desc.get('keys') or 0, 50)
        self.assertTrue(desc.get('model'))
        self.assertIn('dgtf_config.yaml', desc['params_source'][0])

    def test_chat_style_shim_identity(self):
        from dgtf_engine.sa import chat_style as new
        from dgtf_super_agent.src.dgtf_arch import chat_style as old
        self.assertIs(old.humanize, new.humanize)
        self.assertIs(old.build_system_prompt, new.build_system_prompt)

    def test_sa_uses_engine_model(self):
        from dgtf_engine.sa import params as ep
        from dgtf_super_agent.src import agent_loop as al
        self.assertEqual(al._engine_model(), ep.llm_model())

    def test_backend_uses_engine_model(self):
        from dgtf_engine.sa import params as ep
        from dgtf_super_agent.src import backend_impls as bi
        self.assertEqual(bi._engine_chat_model(), ep.llm_model())


if __name__ == '__main__':
    unittest.main()