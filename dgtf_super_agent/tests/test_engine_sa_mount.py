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


class TestEngineTasksBridge(unittest.TestCase):
    def test_submit_wait_list_with_fake_runner(self):
        import sys
        import types
        from pathlib import Path as _P
        from unittest import mock
        fake = types.SimpleNamespace(
            find_engine=lambda: _P(__file__),
            start_task=lambda q, o: 't1',
            get_task=lambda tid: {'id': 't1', 'status': 'done',
                                  'output_name': '', 'session_id': 's'},
            list_tasks=lambda: [{'id': 't1', 'status': 'done'}])
        with mock.patch.dict(sys.modules,
                             {'dgtf_app.engine_runner': fake}):
            from dgtf_engine.sa import tasks as T
            r = T.submit('x', session_id='s')
            self.assertEqual(r['task_id'], 't1')
            self.assertTrue(T.available())
            self.assertEqual(T.wait('t1', timeout=2)['status'], 'done')
            self.assertEqual(T.list_tasks(1)[0]['id'], 't1')


class TestEngineChatModules(unittest.TestCase):
    def test_chat_context_moved(self):
        from dgtf_engine.sa import chat_context as ec
        from dgtf_super_agent.src.dgtf_arch import chat_context as oc
        self.assertIs(oc.finalize_answer, ec.finalize_answer)
        self.assertIs(oc.capability_answer, ec.capability_answer)
        self.assertTrue(str(ec.ROOT).endswith('Meta-DGTF-道生三阶模型'))

    def test_chat_actions_moved(self):
        from dgtf_engine.sa import chat_actions as ea
        from dgtf_super_agent.src.dgtf_arch import chat_actions as oa
        self.assertIs(oa.simple_task_action, ea.simple_task_action)
        r = ea.simple_task_action('今天几号？')
        self.assertTrue(r and r.get('ok'), r)
        self.assertIn('年', r.get('answer', ''))


class TestEngineSaCore(unittest.TestCase):
    def test_sa_core_moved(self):
        from dgtf_engine.sa import sa_core as es
        from dgtf_super_agent.src.dgtf_arch import sa_core as os
        self.assertIs(os.run_core, es.run_core)
        self.assertIs(os._cloud_answer_result, es._cloud_answer_result)


class TestEngineAgentLoop(unittest.TestCase):
    def test_agent_loop_forwarder(self):
        from dgtf_engine.sa import agent_loop as ea
        from dgtf_super_agent.src import agent_loop as oa
        self.assertIs(oa.TOOLS, ea.TOOLS)
        self.assertIs(oa._exec_tool, ea._exec_tool)
        self.assertEqual(oa.WORK_ROOT, ea.WORK_ROOT)
        r = ea._exec_tool('list_files', {'path': 'dgtf_app', 'max': 3})
        self.assertTrue(r.get('ok'), r)
        self.assertEqual(len(ea.TOOLS), 51)


class TestEngineBackends(unittest.TestCase):
    def test_backend_modules_moved(self):
        from dgtf_engine.sa import backend_impls as ei, backend_dispatch as ed
        from dgtf_super_agent.src import backend_impls as oi
        from dgtf_super_agent.src import backend_dispatch as od
        self.assertIs(oi.build_registry, ei.build_registry)
        self.assertIs(od.plan, ed.plan)
        self.assertIs(od.needs_tools, ed.needs_tools)
        self.assertIs(ei.BackendPort, ed.BackendPort)
        reg = ei.build_registry()
        names = reg.all() if hasattr(reg, 'all') else []
        self.assertGreaterEqual(len(names), 10)


class TestNoLegacyImports(unittest.TestCase):
    PATTERNS = (
        'dgtf_super_agent.src.dgtf_arch.sa_core',
        'dgtf_super_agent.src.agent_loop',
        'dgtf_super_agent.src.backend_impls',
        'dgtf_super_agent.src.backend_dispatch',
        'from .agent_loop', 'from ..agent_loop',
        'from .backend_impls', 'from .backend_dispatch',
        'from ..backend_impls', 'from ..backend_dispatch',
    )

    def test_no_legacy_imports_in_internal_code(self):
        from pathlib import Path as _P
        root = _P(__file__).resolve().parents[2]
        bad = []
        for base in ('dgtf_super_agent/src', 'dgtf_app'):
            for f in (root / base).rglob('*.py'):
                if 'dgtf_engine' in f.parts:
                    continue
                text = f.read_text(encoding='utf-8', errors='replace')
                for pat in self.PATTERNS:
                    if pat in text:
                        bad.append(str(f.relative_to(root)) + ' :: ' + pat)
        self.assertEqual(bad, [])


class TestEngineSupportModules(unittest.TestCase):
    def test_support_modules_moved(self):
        from dgtf_engine.sa import clock as ec, profiles as ep
        from dgtf_engine.sa import permission_policy as epp
        from dgtf_super_agent.src import clock as oc
        from dgtf_super_agent.src import profiles as op
        from dgtf_super_agent.src import permission_policy as opp
        self.assertIs(oc.now_line, ec.now_line)
        self.assertIs(op.normalize, ep.normalize)
        self.assertIs(opp.sa_permission, epp.sa_permission)
        self.assertEqual(len(ec.now_line()) > 5, True)
        self.assertIn('2026', ec.now_line())
        self.assertEqual(ep.normalize('fast'), 'fast')

