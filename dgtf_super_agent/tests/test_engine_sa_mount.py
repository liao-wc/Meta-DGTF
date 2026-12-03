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


class TestEngineConfigBridge(unittest.TestCase):
    def test_engine_config_defaults(self):
        from unittest import mock
        from dgtf_app import agent_console as ac
        with mock.patch('dgtf_engine.sa.params.sa_defaults',
                        return_value={'model': 'engine-x',
                                      'web_enabled': False}):
            self.assertEqual(ac.engine_config_defaults(),
                             {'model': 'engine-x', 'allow_web': False})

    def test_engine_params_authoritative(self):
        import json
        import tempfile
        from pathlib import Path as _P
        from unittest import mock
        from dgtf_app import agent_console as ac
        tmp = _P(tempfile.mkdtemp()) / 'config.json'
        tmp.write_text(json.dumps({'model': 'user-x',
                                   'allow_web': False}), encoding='utf-8')
        with mock.patch.object(ac, 'CONFIG_PATH', tmp),                 mock.patch.object(ac, 'engine_config_defaults',
                                  return_value={'model': 'engine-y',
                                                'allow_web': True}):
            cfg = ac.load_config()
        self.assertEqual(cfg['model'], 'engine-y')
        self.assertTrue(cfg['allow_web'])
        self.assertTrue(cfg['engine_params_applied'])

