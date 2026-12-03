# -*- coding: utf-8 -*-
import os
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import chat_orchestrator as co  # noqa: E402
import pytest  # noqa: E402

os.environ.setdefault("DGTF_TECH_RADAR", "0")
os.environ.setdefault("DGTF_WEB_RESEARCH", "0")


@pytest.fixture(autouse=True)
def _clear_direct_cache():
    try:
        co._DIRECT_CACHE.clear()
    except Exception:
        pass
    yield
    try:
        co._DIRECT_CACHE.clear()
    except Exception:
        pass


def test_tool_task_not_direct(monkeypatch):
    assert co.run_direct_chat('修改文件并运行测试')['ok'] is False


def test_remote_wins(monkeypatch):
    def fake(task, ctx, reg, planned=None):
        chain = (planned or {}).get('chain') or []
        if chain and chain[0] == 'remote':
            return {'ok': True, 'answer': 'remote-answer', 'backend': 'remote',
                    'attempts': []}
        return {'ok': True, 'answer': 'local-answer', 'backend': 'mission',
                'attempts': []}
    monkeypatch.setattr(co.bd, 'dispatch', fake)
    monkeypatch.setattr(co.bd, 'needs_tools', lambda *a, **k: False)
    monkeypatch.setattr(co.bd, 'write_intent', lambda *a, **k: False)
    r = co.run_direct_chat('你好', timeout=10)
    assert r['ok'] and r['backend'] == 'remote'
    assert r['answer'] == 'remote-answer'


def test_local_fallback(monkeypatch):
    def fake(task, ctx, reg, planned=None):
        chain = (planned or {}).get('chain') or []
        if chain and chain[0] == 'remote':
            return {'ok': False, 'backend': 'remote', 'attempts': []}
        return {'ok': True, 'answer': 'local-answer', 'backend': 'mission',
                'attempts': []}
    monkeypatch.setattr(co.bd, 'dispatch', fake)
    monkeypatch.setattr(co.bd, 'needs_tools', lambda *a, **k: False)
    monkeypatch.setattr(co.bd, 'write_intent', lambda *a, **k: False)
    r = co.run_direct_chat('你好', timeout=10)
    assert r['ok'] and r['backend'] == 'mission'
    assert r['answer'] == 'local-answer'

def test_answer_quality_rejects_bad():
    assert co.answer_quality('你好', '') == (False, 'empty')
    assert co.answer_quality('你好', '你好') == (False, 'question_echo')
    assert co.answer_quality('你好', 'DSH 执行失败：x')[0] is False
    assert co.answer_quality('你好', '好的，我是 SA。')[0] is True


def test_bad_remote_answer_uses_local(monkeypatch):
    calls = {'n': 0}

    def fake(task, ctx, reg, planned=None):
        chain = (planned or {}).get('chain') or []
        if chain and chain[0] == 'remote':
            calls['n'] += 1
            return {'ok': True, 'answer': '你好', 'backend': 'remote',
                    'attempts': []}
        return {'ok': True, 'answer': '本地有效回答', 'backend': 'mission',
                'attempts': []}
    monkeypatch.setattr(co.bd, 'dispatch', fake)
    monkeypatch.setattr(co.bd, 'needs_tools', lambda *a, **k: False)
    monkeypatch.setattr(co.bd, 'write_intent', lambda *a, **k: False)
    r = co.run_direct_chat('你好', timeout=10)
    assert r['ok'] and r['backend'] == 'mission'
    assert r['answer'] == '本地有效回答'

def test_answer_relevance_guards():
    assert co.answer_relevance('"量子纠缠"是什么', '量子纠缠是一种关联') == (True, 'quoted_anchor_hit')
    assert co.answer_relevance('"量子纠缠"是什么', '我不知道') [0] is False
    assert co.answer_relevance('1+1等于几', '二') [0] is False
    assert co.answer_relevance('1+1等于几', '2') [0] is True
    assert co.answer_relevance('Python decorator 怎么用', 'xyz')[0] is False
    assert co.answer_relevance('Python decorator 怎么用', '用 @ 语法')[0] is True

def test_local_task_readme_title():
    r = co.try_local_task('读取 README.md 第一行标题')
    assert r and r['ok'] and r['backend'] == 'local_fs'
    assert r['answer']


def test_local_task_line_count():
    r = co.try_local_task('读取 README.md 行数')
    assert r and r['ok'] and r['answer'].isdigit()


def test_local_task_rejects_outside_path():
    r = co.try_local_task('读取 ../../etc/passwd 第一行')
    assert r is None or r.get('ok') is False

def test_safe_python_print():
    r = co.try_local_task('运行 python -c "print(1+1)" 并只回答数字')
    assert r and r['ok'] and r['answer'] == '2' and r['backend'] == 'local_exec'


def test_safe_python_print_rejects_code():
    assert co.try_local_task('运行 python -c "import os; print(1)"') is None

def test_memory_injected_into_ctx(monkeypatch):
    seen = {}

    def fake(task, ctx, reg, planned=None):
        seen['extra'] = ctx.get('system_extra')
        return {'ok': True, 'answer': '记忆回答', 'backend': 'remote',
                'attempts': []}
    monkeypatch.setattr(co.bd, 'dispatch', fake)
    monkeypatch.setattr(co.bd, 'needs_tools', lambda *a, **k: False)
    monkeypatch.setattr(co.bd, 'write_intent', lambda *a, **k: False)
    from dgtf_super_agent.src import memory_search as ms
    monkeypatch.setattr(ms, 'search', lambda q, limit=8: {
        'ok': True, 'results': [{'source': 'fact', 'score': 30,
                                 'key': 'user.code', 'text': '蓝鲸七号'}]})
    r = co.run_direct_chat('我的代号是什么', timeout=10)
    assert r['ok']
    assert '蓝鲸七号' in (seen.get('extra') or '')

def test_safe_command_git_status():
    r = co.try_local_task('运行 "git status --short" 并只给输出')
    assert r and r['backend'] == 'local_exec'


def test_safe_command_rejects_shell_metachar():
    assert co.try_local_task('运行 "git status; rm -rf /"') is None
    assert co.try_local_task('运行 "rm -rf /"') is None

def test_memory_cache_reused(monkeypatch):
    calls = {'n': 0}

    def fake_search(q, limit=8):
        calls['n'] += 1
        return {'ok': True, 'results': [{'source': 'fact', 'score': 30,
                                          'key': 'k', 'text': 'v'}]}
    from dgtf_super_agent.src import memory_search as ms
    monkeypatch.setattr(ms, 'search', fake_search)
    co._MEM_CACHE.clear()
    assert 'k' in co._mem_cached('test-cache-q')
    assert 'k' in co._mem_cached('test-cache-q')
    assert calls['n'] == 1

def test_can_local_task_predicate():
    assert co.can_local_task('读取 README.md 第一行标题')
    assert co.can_local_task('运行 python -c "print(1+1)" 并只回答数字')
    assert co.can_local_task('运行 "git status --short"')
    assert not co.can_local_task('你好')

def test_fs_stats_count():
    r = co.try_local_task('统计项目根目录下 .py 文件数量')
    assert r and r['ok'] and r['answer'].isdigit() and int(r['answer']) > 0


def test_fs_find_file():
    r = co.try_local_task('查找 README.md')
    assert r and r['ok'] and 'readme.md' in r['answer'].lower()


def test_can_local_fs_stats():
    assert co.can_local_task('统计项目根目录下 .py 文件数量')

def test_memory_write_and_recall(tmp_path, monkeypatch):
    monkeypatch.setattr(co, '_FACTS_FILE', tmp_path / 'facts.json')
    monkeypatch.setattr(co, '_MEM_CACHE', {})
    r = co.maybe_remember('请记住：我的项目代号是蓝鲸七号。')
    assert r and r['ok'] and '蓝鲸七号' in r['answer']
    assert (tmp_path / 'facts.json').is_file()
    from dgtf_super_agent.src import memory_search as ms
    # 真实 search 指向生产 facts；这里直接验证写入结构
    import json
    d = json.loads((tmp_path / 'facts.json').read_text(encoding='utf-8'))
    assert any('蓝鲸七号' in str(v.get('value')) for v in d['facts'].values())

def test_norm_fact_strips_instruction():
    assert co._norm_fact('我的项目代号是蓝鲸七号。只回复收到') == '我的项目代号是蓝鲸七号'

def test_file_summary_uses_remote(monkeypatch):
    monkeypatch.setattr(co, '_direct_remote_answer',
                        lambda prompt, **k: '这是一段针对文件的总结')
    r = co.try_local_task('读取 README.md 并总结一句话')
    assert r and r['ok'] and r['backend'] == 'local_file_remote'
    assert '总结' in r['answer']

def test_code_search_real_rg():
    r = co.try_local_task('搜索 "_agent_local_chat_async_worker"')
    assert r and r['ok'] and r['backend'] == 'local_grep'
    assert 'server.py' in r['answer']


def test_code_search_remote_explain(monkeypatch):
    monkeypatch.setattr(co, '_direct_remote_answer',
                        lambda prompt, **k: '该函数负责本地对话 worker。')
    r = co.try_local_task('搜索 "_agent_local_chat_async_worker" 并说明它做什么')
    assert r and r['ok'] and r['backend'] == 'local_code_remote'

def test_file_edit_exact_replace(tmp_path):
    p = tmp_path / 'edit_test.md'
    p.write_text('alpha 旧值\n', encoding='utf-8')
    import shutil, uuid
    dst = co._root() / 'dgtf_memory' / ('_edit_test_%s.md' % uuid.uuid4().hex[:8])
    dst.write_text(p.read_text(encoding='utf-8'), encoding='utf-8')
    try:
        r = co.try_local_task('把 dgtf_memory/%s 中的 "alpha" 改成 "beta"' % dst.name)
        assert r and r['ok'] and r['backend'] == 'local_edit'
        assert dst.read_text(encoding='utf-8').startswith('beta')
        assert r.get('backup')
    finally:
        try: dst.unlink()
        except Exception: pass


def test_file_edit_rejects_nonunique(tmp_path):
    import uuid
    dst = co._root() / 'dgtf_memory' / ('_edit_test_%s.md' % uuid.uuid4().hex[:8])
    dst.write_text('x x\n', encoding='utf-8')
    try:
        r = co.try_local_task('把 dgtf_memory/%s 中的 "x" 改成 "y"' % dst.name)
        assert r and r['ok'] is False
    finally:
        try: dst.unlink()
        except Exception: pass

def test_multi_file_summary(monkeypatch):
    monkeypatch.setattr(co, '_direct_remote_answer',
                        lambda prompt, **k: 'README 是项目说明，PROJECT_LAYOUT 是目录结构。')
    r = co.try_local_task('比较 README.md 和 PROJECT_LAYOUT.md 说明两者区别')
    assert r and r['ok'] and r['backend'] == 'local_file_remote'
    assert 'README' in r['answer']

def test_multi_step_parallel_local():
    r = co.try_local_task('统计项目根目录下 .py 文件数量；读取 README.md 第一行标题')
    assert r and r['ok'] and r['backend'] == 'local_multi'
    assert 'Meta-DGTF' in r['answer']

def test_file_edit_rollback():
    import uuid
    name = '_edit_rb_%s.md' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('alpha 原值\n', encoding='utf-8')
    try:
        r = co.try_local_task('把 dgtf_memory/%s 中的 "alpha" 改成 "beta"' % name)
        assert r and r['ok']
        assert dst.read_text(encoding='utf-8').startswith('beta')
        r2 = co.try_local_task('回滚 dgtf_memory/%s' % name)
        assert r2 and r2['ok'] and r2['detail'] == 'rollback'
        assert dst.read_text(encoding='utf-8').startswith('alpha')
    finally:
        try: dst.unlink()
        except Exception: pass

def test_rollback_missing_backup():
    r = co.try_local_task('回滚 dgtf_memory/no_such_backup_xyz.md')
    assert r is None or r.get('ok') is False


def test_rollback_rejects_outside_path():
    r = co.try_local_task('回滚 ../../etc/passwd')
    assert r is None or r.get('ok') is False

def test_system_info_memory():
    r = co.try_local_task('本机内存是多少？只回答内存信息')
    assert r and r['ok'] and r['backend'] == 'local_sys'
    assert 'GB' in r['answer']


def test_system_info_clock():
    r = co.try_local_task('现在几点了？')
    assert r and r['ok'] and ':' in r['answer']

def test_file_create_and_append():
    import uuid
    name = '_write_test_%s.md' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    try:
        r = co.try_local_task('新建 dgtf_memory/%s，内容："hello create"' % name)
        assert r and r['ok'] and dst.read_text(encoding='utf-8').startswith('hello create')
        r2 = co.try_local_task('追加到 dgtf_memory/%s 内容："hello append"' % name)
        assert r2 and r2['ok'] and 'hello append' in dst.read_text(encoding='utf-8')
        assert r2.get('backup')
    finally:
        try: dst.unlink()
        except Exception: pass


def test_file_create_no_overwrite():
    import uuid
    name = '_write_test_%s.md' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('old', encoding='utf-8')
    try:
        r = co.try_local_task('新建 dgtf_memory/%s，内容："new"' % name)
        assert r and r['ok'] is False and 'file_exists' in str(r.get('error'))
        assert dst.read_text(encoding='utf-8') == 'old'
    finally:
        try: dst.unlink()
        except Exception: pass

def test_multi_file_edit():
    import uuid
    a = co._root() / 'dgtf_memory' / ('_mf_a_%s.md' % uuid.uuid4().hex[:8])
    b = co._root() / 'dgtf_memory' / ('_mf_b_%s.md' % uuid.uuid4().hex[:8])
    a.write_text('alpha A\n', encoding='utf-8')
    b.write_text('alpha B\n', encoding='utf-8')
    try:
        r = co.try_local_task(
            '把 dgtf_memory/%s 和 dgtf_memory/%s 中的 "alpha" 改成 "beta"' % (a.name, b.name))
        assert r and r['ok'] and r['detail'] == 'multi_file_edit'
        assert a.read_text(encoding='utf-8').startswith('beta')
        assert b.read_text(encoding='utf-8').startswith('beta')
    finally:
        for f in (a, b):
            try: f.unlink()
            except Exception: pass


def test_multi_file_edit_all_or_nothing():
    import uuid
    a = co._root() / 'dgtf_memory' / ('_mf_a_%s.md' % uuid.uuid4().hex[:8])
    b = co._root() / 'dgtf_memory' / ('_mf_b_%s.md' % uuid.uuid4().hex[:8])
    a.write_text('alpha A\n', encoding='utf-8')
    b.write_text('alpha alpha B\n', encoding='utf-8')
    try:
        r = co.try_local_task(
            '把 dgtf_memory/%s 和 dgtf_memory/%s 中的 "alpha" 改成 "beta"' % (a.name, b.name))
        assert r and r['ok'] is False
        assert a.read_text(encoding='utf-8').startswith('alpha')
    finally:
        for f in (a, b):
            try: f.unlink()
            except Exception: pass

def test_line_edit_replace_and_insert():
    import uuid
    name = '_line_test_%s.md' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('L1\nL2\nL3\n', encoding='utf-8')
    try:
        r = co.try_local_task('把 dgtf_memory/%s 第 2 行改成 "L2-new"' % name)
        assert r and r['ok'] and 'L2-new' in dst.read_text(encoding='utf-8')
        r2 = co.try_local_task('在 dgtf_memory/%s 第 1 行后插入 "L1-insert"' % name)
        assert r2 and r2['ok'] and 'L1-insert' in dst.read_text(encoding='utf-8')
        assert r2.get('backup')
    finally:
        try: dst.unlink()
        except Exception: pass

def test_generate_and_save(monkeypatch):
    monkeypatch.setattr(co, '_direct_remote_answer',
                        lambda prompt, **k: '这是生成的内容。')
    import uuid
    name = '_gen_test_%s.md' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    try:
        r = co.try_local_task('写一段关于SA的介绍，保存到 dgtf_memory/%s' % name)
        assert r and r['ok'] and r['backend'] == 'local_file_gen'
        assert '生成的内容' in dst.read_text(encoding='utf-8')
        assert r.get('path')
    finally:
        try: dst.unlink()
        except Exception: pass

def test_run_pytest_local():
    import uuid
    name = '_sa_test_%s.py' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('def test_ok():\n    assert True\n', encoding='utf-8')
    try:
        r = co.try_local_task('运行 pytest dgtf_memory/%s -q' % name)
        assert r and r['ok'] and 'passed' in (r.get('answer') or '')
    finally:
        try: dst.unlink()
        except Exception: pass

def test_run_pytest_with_chinese_suffix():
    import uuid
    name = '_sa_test2_%s.py' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('def test_ok():\n    assert True\n', encoding='utf-8')
    try:
        r = co.try_local_task('运行 pytest dgtf_memory/%s -q 并报告结果。' % name)
        assert r and r['ok'] and 'passed' in (r.get('answer') or '')
    finally:
        try: dst.unlink()
        except Exception: pass

def test_file_diff():
    import uuid
    a = co._root() / 'dgtf_memory' / ('_diff_a_%s.md' % uuid.uuid4().hex[:8])
    b = co._root() / 'dgtf_memory' / ('_diff_b_%s.md' % uuid.uuid4().hex[:8])
    a.write_text('L1\nL2\n', encoding='utf-8')
    b.write_text('L1\nL2-new\n', encoding='utf-8')
    try:
        r = co.try_local_task('比较 dgtf_memory/%s 和 dgtf_memory/%s 的差异' % (a.name, b.name))
        assert r and r['ok'] and r['backend'] == 'local_diff'
        assert r['added'] >= 1 and 'L2-new' in r['answer']
    finally:
        for f in (a, b):
            try: f.unlink()
            except Exception: pass

def test_file_ops_copy_rename_mkdir():
    import uuid
    base = co._root() / 'dgtf_memory'
    a = base / ('_ops_a_%s.md' % uuid.uuid4().hex[:8])
    b = base / ('_ops_b_%s.md' % uuid.uuid4().hex[:8])
    d = base / ('_ops_dir_%s' % uuid.uuid4().hex[:8])
    a.write_text('copy me\n', encoding='utf-8')
    try:
        r = co.try_local_task('复制 dgtf_memory/%s 到 dgtf_memory/%s' % (a.name, b.name))
        assert r and r['ok'] and b.read_text(encoding='utf-8').startswith('copy me')
        c = base / ('_ops_c_%s.md' % uuid.uuid4().hex[:8])
        r2 = co.try_local_task('重命名 dgtf_memory/%s 为 dgtf_memory/%s' % (b.name, c.name))
        assert r2 and r2['ok'] and c.exists() and not b.exists()
        r3 = co.try_local_task('新建目录 dgtf_memory/%s' % d.name)
        assert r3 and r3['ok'] and d.is_dir()
        c.unlink(missing_ok=True)
        try: d.rmdir()
        except Exception: pass
    finally:
        for f in (a, b):
            try: f.unlink()
            except Exception: pass
        try: d.rmdir()
        except Exception: pass

def test_edit_auto_rollback_on_syntax_error():
    import uuid
    name = '_syntax_%s.py' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('x = 1\n', encoding='utf-8')
    try:
        r = co.try_local_task('把 dgtf_memory/%s 中的 "x = 1" 改成 "x = ("' % name)
        assert r and r['ok'] is False
        assert 'syntax_invalid_rolled_back' in str(r.get('error'))
        assert dst.read_text(encoding='utf-8') == 'x = 1\n'
    finally:
        try: dst.unlink()
        except Exception: pass


def test_edit_auto_rollback_on_bad_json():
    import uuid
    name = '_syntax_%s.json' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('{"a": 1}\n', encoding='utf-8')
    try:
        r = co.try_local_task('把 dgtf_memory/%s 中的 "1" 改成 "["' % name)
        assert r and r['ok'] is False
        assert 'syntax_invalid_rolled_back' in str(r.get('error'))
        assert dst.read_text(encoding='utf-8') == '{"a": 1}\n'
    finally:
        try: dst.unlink()
        except Exception: pass

def test_create_invalid_py_auto_removed():
    import uuid
    name = '_syntax_new_%s.py' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    try:
        r = co.try_local_task('新建 dgtf_memory/%s，内容："x = ("' % name)
        assert r and r['ok'] is False
        assert not dst.exists()
    finally:
        try: dst.unlink()
        except Exception: pass


def test_append_invalid_py_rolled_back():
    import uuid
    name = '_syntax_app_%s.py' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('x = 1\n', encoding='utf-8')
    try:
        r = co.try_local_task('追加到 dgtf_memory/%s 内容："x = ("' % name)
        assert r and r['ok'] is False
        assert dst.read_text(encoding='utf-8') == 'x = 1\n'
    finally:
        try: dst.unlink()
        except Exception: pass

def test_self_check_retry(monkeypatch):
    calls = {'n': 0}
    def fake(task, ctx, reg, planned=None):
        chain = (planned or {}).get('chain') or []
        if chain and chain[0] == 'remote':
            calls['n'] += 1
            if calls['n'] == 1:
                ans = 'bad-answer'
            else:
                ans = ('递归是函数在自身定义中调用自身的一种方法，'
                       '通常需要明确的终止条件与规模递减，'
                       '常用于树遍历、分治算法和数学归纳类问题。')
            return {'ok': True, 'answer': ans, 'backend': 'remote', 'attempts': []}
        return {'ok': False, 'backend': 'mission', 'attempts': []}
    monkeypatch.setattr(co.bd, 'dispatch', fake)
    monkeypatch.setattr(co.bd, 'needs_tools', lambda *a, **k: False)
    monkeypatch.setattr(co.bd, 'write_intent', lambda *a, **k: False)
    checks = {'n': 0}
    def fake_check(q, a, timeout=8.0):
        checks['n'] += 1
        return checks['n'] > 1
    monkeypatch.setattr(co, '_answer_self_check', fake_check)
    _long_q = ('请详细解释递归的概念、终止条件、常见应用场景、'
               '与迭代的区别、适用边界、性能代价和工程实践中的注意事项，'
               '并给出一个可运行示例。')
    assert len(_long_q) >= 50
    r = co.run_direct_chat(_long_q, timeout=10)
    assert r['ok']
    assert '递归' in r['answer']
    assert calls['n'] == 2

def test_json_field_read():
    import json, uuid
    name = '_jsonread_%s.json' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text(json.dumps({'a': {'b': 42}}, ensure_ascii=False), encoding='utf-8')
    try:
        r = co.try_local_task('读取 dgtf_memory/%s 的 a.b' % name)
        assert r and r['ok'] and r['backend'] == 'local_json'
        assert '42' in r['answer']
    finally:
        try: dst.unlink()
        except Exception: pass


def test_json_field_missing():
    import json, uuid
    name = '_jsonread_%s.json' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('{"a": 1}', encoding='utf-8')
    try:
        r = co.try_local_task('读取 dgtf_memory/%s 的 no.such' % name)
        assert r and r['ok'] is False
        assert 'field_not_found' in str(r.get('error'))
    finally:
        try: dst.unlink()
        except Exception: pass

def test_answer_relevance_accepts_chinese_translation():
    ok, why = co.answer_relevance(
        'Please explain recursion base case and caveats.',
        '递归需要明确终止条件，并注意调用栈深度与性能代价。')
    assert ok is True and why == 'translated_ok'

def test_json_field_write():
    import json, uuid
    name = '_jsonwrite_%s.json' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('{"a": {"b": 1}}', encoding='utf-8')
    try:
        r = co.try_local_task('把 dgtf_memory/%s 的 a.b 设为 42' % name)
        assert r and r['ok'] and r['backend'] == 'local_json'
        assert json.loads(dst.read_text(encoding='utf-8'))['a']['b'] == 42
        assert r.get('backup')
    finally:
        try: dst.unlink()
        except Exception: pass


def test_json_field_write_new_key():
    import json, uuid
    name = '_jsonwrite_%s.json' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('{}', encoding='utf-8')
    try:
        r = co.try_local_task('把 dgtf_memory/%s 的 x.y 设为 "hello"' % name)
        assert r and r['ok']
        assert json.loads(dst.read_text(encoding='utf-8'))['x']['y'] == 'hello'
    finally:
        try: dst.unlink()
        except Exception: pass

def test_fs_meta_tree_size_mtime():
    import uuid
    d = co._root() / 'dgtf_memory' / ('_meta_%s' % uuid.uuid4().hex[:8])
    d.mkdir(parents=True, exist_ok=True)
    f = d / 'a.txt'
    f.write_text('hello meta\n', encoding='utf-8')
    try:
        r = co.try_local_task('列出 dgtf_memory/%s 目录树' % d.name)
        assert r and r['ok'] and r['detail'] == 'dir_tree' and 'a.txt' in r['answer']
        r2 = co.try_local_task('dgtf_memory/%s/a.txt 多大' % d.name)
        assert r2 and r2['ok'] and r2['detail'] == 'file_size'
        r3 = co.try_local_task('dgtf_memory/%s/a.txt 修改时间' % d.name)
        assert r3 and r3['ok'] and r3['detail'] == 'file_mtime'
    finally:
        try: f.unlink()
        except Exception: pass
        try: d.rmdir()
        except Exception: pass

def test_long_question_timeout_budget(monkeypatch):
    seen = {}
    def fake(task, ctx, reg, planned=None):
        seen['bt'] = ctx.get('backend_timeout_s')
        chain = (planned or {}).get('chain') or []
        if 'remote' in chain:
            return {'ok': True,
                    'answer': ('递归是函数在自身定义中调用自身的方法，'
                               '必须有终止条件与规模递减，常用于树遍历与分治。'),
                    'backend': 'remote', 'attempts': []}
        return {'ok': False, 'backend': 'mission', 'attempts': []}
    monkeypatch.setattr(co.bd, 'dispatch', fake)
    monkeypatch.setattr(co.bd, 'needs_tools', lambda *a, **k: False)
    monkeypatch.setattr(co.bd, 'write_intent', lambda *a, **k: False)
    monkeypatch.setattr(co, '_answer_self_check', lambda *a, **k: True)
    q = ('请详细说明递归与迭代在可读性、性能、栈深限制、调试难度、'
         '适用数据结构、工程实践、错误处理、可测试性和团队协作方面的差异，'
         '并给出选择建议，同时结合真实项目中的代码示例和性能测试数据说明。')
    assert len(q) >= 80
    r = co.run_direct_chat(q, timeout=25)
    assert r['ok']
    assert seen['bt'] >= 35

def test_direct_answer_cache(monkeypatch):
    co._DIRECT_CACHE.clear()
    calls = {'n': 0}
    def fake(task, ctx, reg, planned=None):
        chain = (planned or {}).get('chain') or []
        if 'remote' in chain:
            calls['n'] += 1
            return {'ok': True,
                    'answer': '缓存测试答案：这是一个足够长且不重复的中文回答内容。',
                    'backend': 'remote', 'attempts': []}
        return {'ok': False, 'backend': 'mission', 'attempts': []}
    monkeypatch.setattr(co.bd, 'dispatch', fake)
    monkeypatch.setattr(co.bd, 'needs_tools', lambda *a, **k: False)
    monkeypatch.setattr(co.bd, 'write_intent', lambda *a, **k: False)
    monkeypatch.setattr(co, '_answer_self_check', lambda *a, **k: True)
    q = '缓存测试问题：请说明缓存命中与回退的关系。'
    r1 = co.run_direct_chat(q, timeout=10)
    r2 = co.run_direct_chat(q, timeout=10)
    assert r1['ok'] and r2['ok']
    assert r2.get('backend') == 'cache' and r2.get('cached') is True
    assert calls['n'] == 1
    co._DIRECT_CACHE.clear()

def test_direct_cache_ttl_and_capacity(monkeypatch):
    co._DIRECT_CACHE.clear()
    monkeypatch.setattr(co, '_DIRECT_CACHE_TTL', 0.01)
    co._cache_put('q1', {'answer': 'a1'})
    assert co._cache_get('q1') is not None
    import time as _t
    _t.sleep(0.05)
    assert co._cache_get('q1') is None
    monkeypatch.setattr(co, '_DIRECT_CACHE_TTL', 600.0)
    monkeypatch.setattr(co, '_DIRECT_CACHE_MAX', 2)
    co._DIRECT_CACHE.clear()
    co._cache_put('a', {'answer': '1'})
    co._cache_put('b', {'answer': '2'})
    co._cache_put('c', {'answer': '3'})
    assert len(co._DIRECT_CACHE) <= 2
    assert co._cache_key('  Hello \n World  ') == co._cache_key('hello world')
    co._DIRECT_CACHE.clear()

def test_project_overview():
    r = co.try_local_task('请介绍一下这个项目')
    assert r and r['ok'] and r['backend'] == 'local_project'
    assert 'Meta-DGTF' in r['answer']
    assert '最新发布' in r['answer'] or '顶层目录' in r['answer']

def test_project_overview_remote_detail(monkeypatch):
    monkeypatch.setattr(co, '_direct_remote_answer',
                        lambda prompt, **k: '架构解释：本地事实 + 模型说明。')
    r = co.try_local_task('请介绍一下这个项目的架构')
    assert r and r['ok'] and r['backend'] == 'local_project_remote'
    assert '架构解释' in r['answer']

def test_code_outline_ast():
    import uuid
    name = '_outline_%s.py' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('class A:\n    def m(self):\n        pass\n\ndef f():\n    pass\n',
                   encoding='utf-8')
    try:
        r = co.try_local_task('列出 dgtf_memory/%s 的函数和类结构' % name)
        assert r and r['ok'] and r['backend'] == 'local_ast'
        assert 'class A' in r['answer'] and 'def m' in r['answer']
        assert 'def f' in r['answer']
    finally:
        try: dst.unlink()
        except Exception: pass

def test_read_range():
    import uuid
    name = '_range_%s.md' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('L1\nL2\nL3\nL4\nL5\n', encoding='utf-8')
    try:
        r = co.try_local_task('读取 dgtf_memory/%s 第 2 到 4 行' % name)
        assert r and r['ok'] and r['detail'] == 'read_range'
        assert '2\tL2' in r['answer'] and '4\tL4' in r['answer']
        assert 'L1' not in r['answer'] and 'L5' not in r['answer']
    finally:
        try: dst.unlink()
        except Exception: pass

def test_tail_file():
    import uuid
    name = '_tail_%s.log' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text("\n".join("L%d" % i for i in range(1, 11)) + "\n",
                   encoding='utf-8')
    try:
        r = co.try_local_task('查看 dgtf_memory/%s 最后3行' % name)
        assert r and r['ok'] and r['detail'] == 'tail'
        assert '8\tL8' in r['answer'] and '10\tL10' in r['answer']
        assert '7\tL7' not in r['answer']
    finally:
        try: dst.unlink()
        except Exception: pass

def test_csv_summary():
    import uuid
    name = '_table_%s.csv' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('name,age\nAlice,30\nBob,25\nCara,41\n', encoding='utf-8')
    try:
        r = co.try_local_task('统计 dgtf_memory/%s 的行数和列名' % name)
        assert r and r['ok'] and r['detail'] == 'csv_summary'
        assert r['rows'] == 3 and r['cols'] == 2
        assert 'Alice' in r['answer'] and 'name' in r['answer']
    finally:
        try: dst.unlink()
        except Exception: pass


def test_jsonl_summary():
    import uuid
    name = '_table_%s.jsonl' % uuid.uuid4().hex[:8]
    dst = co._root() / 'dgtf_memory' / name
    dst.write_text('{"a": 1}\n{"a": 2, "b": 3}\n', encoding='utf-8')
    try:
        r = co.try_local_task('统计 dgtf_memory/%s 的字段和条数' % name)
        assert r and r['ok'] and r['detail'] == 'jsonl_summary'
        assert r['rows'] == 2 and 'a' in r['keys'] and 'b' in r['keys']
    finally:
        try: dst.unlink()
        except Exception: pass

def test_engineering_node_version_parse_and_run():
    import pytest
    spec = co._engineering_argv('运行 "node --version"')
    assert spec and spec.get("detail") == "node_version"
    assert spec["argv"][0].endswith("node.exe") or spec["argv"][0] == "node"
    r = co._safe_engineering_task('运行 "node --version"')
    if not r or not r.get("ok"):
        pytest.skip("node unavailable")
    assert "v" in r["answer"] and r["backend"] == "local_engineering"


def test_engineering_rejects_unsafe():
    assert co._engineering_argv('运行 "pnpm publish"').get("error") == \
        "pnpm_command_not_allowed"
    assert co._engineering_argv('运行 "pnpm install -g evil"').get("error") == \
        "pnpm_install_flag_not_allowed"
    assert co._engineering_argv('运行 "rm -rf /"') is None
    assert co._engineering_argv('运行 "node evil; rm -rf /"') is None
    assert co._engineering_argv('运行 "pip install requests"').get("error") in \
        ("venv_required", "python_engineering_command_not_allowed")


def test_engineering_venv_and_pnpm_install_rules(tmp_path):
    old = co._root()
    try:
        co._root = lambda: tmp_path
        assert co._engineering_argv('运行 "python -m venv .venv"').get("detail") == \
            "venv_create"
        r = co._engineering_argv('在 sub 目录运行 "pnpm install"')
        assert r.get("error") in ("path_outside_workspace",)
        (tmp_path / "package.json").write_text("{}", encoding="utf-8")
        r2 = co._engineering_argv('运行 "pnpm install"')
        assert r2.get("detail") == "pnpm_install"
        r3 = co._engineering_argv('运行 "pnpm run dev"')
        assert r3.get("error") == "pnpm_script_not_allowed"
    finally:
        co._root = old

def test_frontend_scaffold_and_browser_e2e(tmp_path, monkeypatch):
    import pytest
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    r = co.try_local_task("创建前端项目 demo-e2e")
    assert r and r.get("ok") and r.get("detail") == "scaffold_static"
    proj = tmp_path / "projects" / "demo-e2e"
    for fn in ("index.html", "styles.css", "app.js", "favicon.svg",
               "package.json", "ACCEPTANCE.md"):
        assert (proj / fn).is_file(), fn
    dup = co.try_local_task("创建前端项目 demo-e2e")
    assert dup and not dup.get("ok") and \
        str(dup.get("error", "")).startswith("project_exists")
    e2e = co.try_local_task("对 projects/demo-e2e 做浏览器 E2E")
    if not e2e or e2e.get("error") in ("edge_not_found",) or \
            str(e2e.get("error", "")).startswith("selenium_unavailable"):
        pytest.skip("browser unavailable")
    assert e2e.get("ok"), e2e
    assert e2e.get("detail") == "browser_e2e"
    assert all(x.get("ok") for x in e2e.get("checks") or [])
    assert e2e.get("screenshot")

def test_product_create_and_verify(tmp_path, monkeypatch):
    import shutil
    shutil.rmtree(tmp_path / "projects" / "demo-prod", ignore_errors=True)
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    text = ("创建产品 demo-prod，需求：做一个可运行的计数器页面；"
            "验收标准：页面包含标题和计数按钮")
    r = co.try_local_task(text)
    assert r and r.get("ok") and r.get("detail") == "product_create"
    proj = tmp_path / "projects" / "demo-prod"
    for fn in ("README.md", "docs/PRODUCT_SPEC.md", "docs/ARCHITECTURE.md",
               "docs/ACCEPTANCE.json", "docs/TASKS.json"):
        assert (proj / fn).is_file(), fn
    v = co.try_local_task("验收产品 demo-prod")
    assert v and v.get("detail") == "product_verify"
    assert v.get("auto_passed") == 4
    assert v.get("manual_pending") == 1
    assert v.get("ok") is True
    t = co.try_local_task("运行产品任务 demo-prod T1")
    assert t and t.get("ok") is True

def test_multilang_go_project_and_java(tmp_path, monkeypatch):
    import pytest
    import shutil
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    tc = co._dsh_toolchain()
    if not tc.get("go") and not tc.get("java"):
        pytest.skip("no portable toolchains")
    if tc.get("go"):
        shutil.rmtree(tmp_path / "projects" / "gt", ignore_errors=True)
        r = co.try_local_task("创建 Go 项目 gt")
        assert r and r.get("ok") and r.get("detail") == "scaffold_go"
        t = co.try_local_task('在 projects/gt 目录运行 "go test ./..."')
        assert t and t.get("ok"), t
        b = co.try_local_task('在 projects/gt 目录运行 "go build"')
        assert b and b.get("ok"), b
        run = co.try_local_task('在 projects/gt 目录运行 "go run ."')
        assert run and run.get("ok") and "hello" in (run.get("answer") or "")
    if tc.get("java"):
        shutil.rmtree(tmp_path / "projects" / "jt", ignore_errors=True)
        r = co.try_local_task("创建 Java 项目 jt")
        assert r and r.get("ok") and r.get("detail") == "scaffold_java"
        c = co.try_local_task('在 projects/jt 目录运行 "javac src/Main.java"')
        assert c and c.get("ok"), c
        run = co.try_local_task('在 projects/jt 目录运行 "java -cp src Main"')
        assert run and run.get("ok") and "hello" in (run.get("answer") or "")


def test_toolchain_install_rejects_unknown():
    r = co._toolchain_install_task("安装 Rust 工具链")
    assert r is not None and r.get("ok") is False

def test_deploy_pipeline_and_publish_gate(tmp_path, monkeypatch):
    import json
    import shutil
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    shutil.rmtree(tmp_path / "projects" / "dp", ignore_errors=True)
    assert co.try_local_task("创建前端项目 dp").get("ok")
    p = co.try_local_task("生成部署产物 projects/dp")
    assert p and p.get("ok") and p.get("detail") == "deploy_plan"
    gate = p.get("gate_id")
    assert gate and len(gate) == 16
    d = co.try_local_task("部署 dry-run projects/dp")
    assert d and d.get("ok"), d
    assert all(x.get("ok") for x in d.get("checks") or [])
    a = co.try_local_task("批准部署 " + gate)
    assert a and a.get("ok") and a.get("detail") == "gate_approved"
    e = co.try_local_task("执行部署 " + gate)
    assert e and e.get("ok") and e.get("detail") == "deploy_executed"
    assert (tmp_path / e["path"] / "deployment.json").is_file()
    x = co.try_local_task("外部发布 projects/dp")
    assert x and x.get("ok") is False and x.get("detail") == "publish_gate"
    assert x.get("error") == "external_publish_requires_human_target_and_explicit_approval"

def test_c_cpp_scaffold_build(tmp_path, monkeypatch):
    import pytest, shutil
    tc = co._dsh_toolchain()
    if not tc.get("gcc"):
        pytest.skip("gcc missing")
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    shutil.rmtree(tmp_path / "projects" / "ct", ignore_errors=True)
    r = co.try_local_task("创建 C++ 项目 ct")
    assert r and r.get("ok") and r.get("detail") == "scaffold_cpp"
    b = co.try_local_task('在 projects/ct 目录运行 "mingw32-make"')
    assert b and b.get("ok"), b
    run = co.try_local_task('在 projects/ct 目录运行 "mingw32-make run"')
    assert run and run.get("ok") and "hello" in (run.get("answer") or "")


def test_dotnet_and_rust_scaffold_build(tmp_path, monkeypatch):
    import pytest, shutil
    tc = co._dsh_toolchain()
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    if tc.get("dotnet"):
        shutil.rmtree(tmp_path / "projects" / "nt", ignore_errors=True)
        assert co.try_local_task("创建 .NET 项目 nt").get("ok")
        b = co.try_local_task('在 projects/nt 目录运行 "dotnet build"')
        assert b and b.get("ok"), b
        run = co.try_local_task('在 projects/nt 目录运行 "dotnet run"')
        assert run and run.get("ok") and "hello" in (run.get("answer") or "")
    if tc.get("cargo"):
        shutil.rmtree(tmp_path / "projects" / "rt", ignore_errors=True)
        assert co.try_local_task("创建 Rust 项目 rt").get("ok")
        b = co.try_local_task('在 projects/rt 目录运行 "cargo build"')
        assert b and b.get("ok"), b
        run = co.try_local_task('在 projects/rt 目录运行 "cargo run"')
        assert run and run.get("ok") and "hello" in (run.get("answer") or "")


def test_vite_scaffold_files(tmp_path, monkeypatch):
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    r = co.try_local_task("创建 Vite 项目 vt")
    assert r and r.get("ok") and r.get("detail") == "vite_scaffold"
    p = tmp_path / "projects" / "vt"
    for fn in ("package.json", "vite.config.js", "index.html",
               "src/main.jsx", "src/App.jsx", "pnpm-workspace.yaml"):
        assert (p / fn).is_file(), fn
    assert "HMR_VERSION" in (p / "src" / "App.jsx").read_text(encoding="utf-8")

def test_autonomous_product_baseline_and_signoff(tmp_path, monkeypatch):
    import shutil
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    monkeypatch.setattr(co, "_product_llm_draft",
                        lambda idea: co._fallback_product_draft(idea))
    shutil.rmtree(tmp_path / "projects" / "ledger-x", ignore_errors=True)
    a = co.try_local_task("自主立项：做一个记账网页，产品名：ledger-x")
    assert a and a.get("ok") and a.get("detail") == "autonomous_baseline"
    gate = a.get("gate_id")
    assert gate and len(gate) == 16
    proj = tmp_path / "projects" / "ledger-x"
    for fn in ("docs/PRODUCT_SPEC.md", "docs/ARCHITECTURE.md",
               "docs/ACCEPTANCE.json", "docs/TASKS.json"):
        assert (proj / fn).is_file(), fn
    before = co.try_local_task("自主验收 projects/ledger-x")
    assert before and not before.get("ok")
    assert before.get("error") == "baseline_not_approved"
    c = co.try_local_task("确认产品基线 " + gate)
    assert c and c.get("ok") and c.get("detail") == "baseline_confirmed"
    v = co.try_local_task("自主验收 projects/ledger-x")
    assert v and v.get("ok") and v.get("detail") == "autonomous_acceptance"
    assert v.get("auto_ok") is True
    fg = v.get("gate_id")
    s = co.try_local_task("最终确认验收 " + fg)
    assert s and s.get("ok") and s.get("detail") == "final_signed"
    assert (proj / "docs/FINAL_ACCEPTANCE_SIGNED.json").is_file()

def test_autonomous_delivery_v1(tmp_path, monkeypatch):
    import shutil
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    monkeypatch.setattr(co, "_product_llm_draft",
                        lambda idea: co._fallback_product_draft(idea))
    monkeypatch.setattr(co, "_delivery_llm_files",
                        lambda proj, docs, kind, error="", task="": {
                            "files": [{"path": "src/App.tsx",
                                       "content": "export default function App(){"
                                                  "return <main className='container'>"
                                                  "<h1>" + proj.name + "</h1></main>}"}],
                            "notes": [], "source": "fixture"})
    shutil.rmtree(tmp_path / "projects" / "deliver-x", ignore_errors=True)
    a = co.try_local_task("自主立项：做一个简单网页，产品名：deliver-x")
    assert a and a.get("ok")
    assert co.try_local_task("确认产品基线 " + a["gate_id"]).get("ok")
    d = co.try_local_task("自主交付 projects/deliver-x")
    assert d and d.get("ok"), d
    assert d.get("detail") == "autonomous_delivery"
    assert d.get("final_gate") and len(d["final_gate"]) == 16
    pkg = tmp_path / d["package"]
    assert (pkg / "manifest.json").is_file()
    assert (pkg / "DELIVERY.md").is_file()
    assert (pkg / "RUNBOOK.md").is_file()
    assert (pkg / "ROLLBACK.md").is_file()
    s = co.try_local_task("最终确认验收 " + d["final_gate"])
    assert s and s.get("ok")

def test_autonomous_delivery_e2e_repair(tmp_path, monkeypatch):
    import shutil
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    monkeypatch.setattr(co, "_product_llm_draft",
                        lambda idea: co._fallback_product_draft(idea))
    monkeypatch.setattr(co, "_delivery_llm_files",
                        lambda proj, docs, kind, error="", task="": {
                            "files": [{"path": "src/App.tsx",
                                       "content": "export default function App(){"
                                                  "return <main><h1>" + proj.name +
                                                  "</h1></main>}"}],
                            "notes": [], "source": "fixture"})
    calls = {"n": 0}
    def fake_e2e(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            return {"ok": False, "error": "fake_e2e_fail", "checks": []}
        return {"ok": True, "load_ms": 100, "checks": [],
                "screenshot": "fake.png"}
    monkeypatch.setattr(co, "_frontend_e2e_task", fake_e2e)
    shutil.rmtree(tmp_path / "projects" / "deliver-e2e", ignore_errors=True)
    a = co.try_local_task("自主立项：做一个简单网页，产品名：deliver-e2e")
    assert a and a.get("ok")
    assert co.try_local_task("确认产品基线 " + a["gate_id"]).get("ok")
    d = co.try_local_task("自主交付 projects/deliver-e2e")
    assert d and d.get("ok"), d
    assert calls["n"] >= 2
    assert any(s.get("stage", "").startswith("repair_e2e")
               for s in d.get("stages") or [])

def test_autonomous_delivery_quality_repair(tmp_path, monkeypatch):
    import shutil
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    monkeypatch.setattr(co, "_product_llm_draft",
                        lambda idea: co._fallback_product_draft(idea))
    monkeypatch.setattr(co, "_delivery_llm_files",
                        lambda proj, docs, kind, error="", task="": {
                            "files": [{"path": "src/App.tsx",
                                       "content": "export default function App(){"
                                                  "return <main><h1>" + proj.name +
                                                  "</h1></main>}"}],
                            "notes": [], "source": "fixture"})
    calls = {"n": 0}
    def fake_quality(proj, kind, build, e2e, backend_test=None):
        calls["n"] += 1
        if calls["n"] == 1:
            return [{"name": "typecheck", "ok": False,
                     "detail": "fake type error"}]
        return [{"name": "typecheck", "ok": True, "detail": ""}]
    monkeypatch.setattr(co, "_delivery_quality", fake_quality)
    shutil.rmtree(tmp_path / "projects" / "deliver-q", ignore_errors=True)
    a = co.try_local_task("自主立项：做一个简单网页，产品名：deliver-q")
    assert a and a.get("ok")
    assert co.try_local_task("确认产品基线 " + a["gate_id"]).get("ok")
    d = co.try_local_task("自主交付 projects/deliver-q")
    assert d and d.get("ok"), d
    assert calls["n"] >= 2
    assert any(s.get("stage", "").startswith("repair_quality")
               for s in d.get("stages") or [])

def test_autonomous_delivery_task_replan(tmp_path, monkeypatch):
    import shutil, json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    monkeypatch.setattr(co, "_product_llm_draft",
                        lambda idea: co._fallback_product_draft(idea))
    monkeypatch.setattr(co, "_delivery_llm_files",
                        lambda proj, docs, kind, error="", task="": {
                            "files": [{"path": "src/App.tsx",
                                       "content": "export default function App(){"
                                                  "return <main><h1>" + proj.name +
                                                  "</h1></main>}"}],
                            "notes": [], "source": "fixture"})
    calls = {"n": 0}
    def fake_quality(proj, kind, build, e2e, backend_test=None):
        calls["n"] += 1
        if calls["n"] < 4:
            return [{"name": "typecheck", "ok": False,
                     "detail": "fake type error"}]
        return [{"name": "typecheck", "ok": True, "detail": ""}]
    monkeypatch.setattr(co, "_delivery_quality", fake_quality)
    shutil.rmtree(tmp_path / "projects" / "deliver-rp", ignore_errors=True)
    a = co.try_local_task("自主立项：做一个简单网页，产品名：deliver-rp")
    assert a and a.get("ok")
    assert co.try_local_task("确认产品基线 " + a["gate_id"]).get("ok")
    d = co.try_local_task("自主交付 projects/deliver-rp")
    assert d and d.get("ok"), d
    assert any(s.get("stage", "").startswith("replan_")
               for s in d.get("stages") or [])
    state = json.loads((tmp_path / "projects" / "deliver-rp" / "docs" /
                        "TASK_STATE.json").read_text(encoding="utf-8"))
    assert int(state.get("round") or 1) >= 2

def test_task_waves_topological():
    tasks = [
        {"id": "T1", "title": "base"},
        {"id": "T2", "title": "api", "depends_on": ["T1"]},
        {"id": "T3", "title": "ui", "blocked_by": "T2"},
    ]
    waves = co._task_waves(tasks)
    assert [[t["id"] for t in w] for w in waves] == [["T1"], ["T2"], ["T3"]]

def test_task_conflict_groups_parallel_scopes():
    tasks = [
        {"id": "T1", "target": "src/A.tsx"},
        {"id": "T2", "target": "src/B.tsx"},
        {"id": "T3", "target": "src/A.tsx"},
    ]
    groups = co._task_conflict_groups(tasks)
    assert [[t["id"] for t in g] for g in groups] == [["T1", "T2"], ["T3"]]


def test_autonomous_delivery_parallel_wave(tmp_path, monkeypatch):
    import shutil, threading, time, json
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    monkeypatch.setattr(co, "_product_llm_draft",
                        lambda idea: co._fallback_product_draft(idea))
    lock = threading.Lock()
    active = {"n": 0, "max": 0}
    def gen(proj, docs, kind, error="", task=""):
        with lock:
            active["n"] += 1
            active["max"] = max(active["max"], active["n"])
        time.sleep(0.25)
        with lock:
            active["n"] -= 1
        return {"files": [{"path": "src/App.tsx",
                           "content": "export default function App(){"
                                      "return <main><h1>" + proj.name +
                                      "</h1></main>}"}],
                "notes": [], "source": "fixture"}
    monkeypatch.setattr(co, "_delivery_llm_files", gen)
    monkeypatch.setattr(co, "_delivery_quality",
                        lambda proj, kind, build, e2e, backend_test=None: [
                            {"name": "ok", "ok": True}])
    shutil.rmtree(tmp_path / "projects" / "deliver-par", ignore_errors=True)
    a = co.try_local_task("自主立项：做一个简单网页，产品名：deliver-par")
    assert a and a.get("ok")
    assert co.try_local_task("确认产品基线 " + a["gate_id"]).get("ok")
    p = tmp_path / "projects" / "deliver-par"
    td = json.loads((p / "docs" / "TASKS.json").read_text(encoding="utf-8"))
    td["tasks"] = [
        {"id": "T1", "title": "A", "status": "pending", "target": "src/A.tsx"},
        {"id": "T2", "title": "B", "status": "pending", "target": "src/B.tsx"},
    ]
    (p / "docs" / "TASKS.json").write_text(
        json.dumps(td, ensure_ascii=False), encoding="utf-8")
    d = co.try_local_task("自主交付 projects/deliver-par")
    assert d and d.get("ok"), d
    assert active["max"] >= 2
    assert any(s.get("stage", "").startswith("parallel_wave")
               for s in d.get("stages") or [])

def test_infer_task_scope_templates():
    assert co._infer_task_scope({"title": "实现后端 API"}) == ["server.py"]
    assert co._infer_task_scope({"title": "补充自动化测试"}) == ["src/App.test.tsx"]
    assert co._infer_task_scope({"title": "实现组件 Header"}) == ["src/components/Header.tsx"]
    assert co._infer_task_scope({"title": "调整样式"}) == ["src/index.css"]
    assert co._infer_task_scope({"title": "运行文档"}) == ["README.md"]
    assert co._infer_task_scope({"title": "核心逻辑"}) == ["src/App.tsx"]

def test_tech_research_task(monkeypatch, tmp_path):
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    def fake(q, per_page=5, timeout=20):
        return {"ok": True, "query": q, "cached": False, "items": [
            {"repo": "facebook/react", "stars": 200000, "license": "MIT",
             "pushed_at": "2026-12-01", "url": "https://github.com/facebook/react",
             "description": "UI library"}]}
    monkeypatch.setattr(co, "_tech_search_github", fake)




def test_ecosystem_repair_task(monkeypatch, tmp_path):
    from dgtf_super_agent.src import ecosystem as eco
    monkeypatch.setattr(co, "_root", lambda: tmp_path)
    monkeypatch.setattr(eco, "build_graph", lambda: {
        "balance": {"score": 81, "status": "balanced", "critical_ok": True,
                    "pending": 0, "guard_ok": True,
                    "anomalies": ["app_flapping"]},
        "nodes": [{"id": "dsh", "status": "off"}]})
    r = co.try_local_task("生态修复")
    assert r and r.get("ok")
    assert r.get("actions")
    assert (tmp_path / "docs" / "reports").is_dir()


def test_research_answer_task(monkeypatch):
    monkeypatch.setattr(co, "_tech_search_github",
                        lambda q, per_page=5, timeout=20: {
                            "ok": True, "query": q, "items": [
                                {"repo": "vitejs/vite", "stars": 70000,
                                 "url": "https://github.com/vitejs/vite",
                                 "license": "MIT", "pushed_at": "2026-12-01",
                                 "description": "frontend tooling"}]})
    monkeypatch.setattr(co, "_research_llm",
                        lambda q, items, **kw: "建议使用 Vite；参考 https://github.com/vitejs/vite")
    assert co.can_local_task("研究回答：Vite 适合什么项目")
    r = co.try_local_task("研究回答：Vite 适合什么项目")
    assert r and r.get("ok")
    assert "参考" in r.get("answer", "")
    assert "vitejs/vite" in r.get("answer", "")
    assert "Vite 官方文档" in r.get("answer", "")
    assert co.can_local_task("React 和 Vite 的最佳实践是什么")
    r2 = co.try_local_task("React 和 Vite 的最佳实践是什么")
    assert r2 and r2.get("ok")


def test_ecosystem_graph_and_brief(tmp_path, monkeypatch):
    from dgtf_super_agent.src import ecosystem as eco
    (tmp_path / "dgtf_memory" / "agent_memory").mkdir(parents=True)
    (tmp_path / "dgtf_memory" / "agent_memory" / "notes.jsonl").write_text(
        '{"n":1}\n', encoding="utf-8")
    (tmp_path / "dgtf_memory" / "autonomy").mkdir(parents=True)
    (tmp_path / "dgtf_memory" / "autonomy" / "guard.json").write_text(
        '{"project_ok": true, "project_anomalies": []}', encoding="utf-8")
    (tmp_path / "deliveries").mkdir()
    (tmp_path / "docs" / "reports").mkdir(parents=True)
    (tmp_path / "docs" / "reports" / "tech_research_x.json").write_text("{}", encoding="utf-8")
    (tmp_path / "projects" / "p" / "docs").mkdir(parents=True)
    (tmp_path / "projects" / "p" / "docs" / "TECH_RADAR.json").write_text("{}", encoding="utf-8")
    def fake_get(url, timeout=2.0):
        if "autonomy/status" in url:
            return {"ok": True, "data": {"pending_proposals": 0}}
        return {"ok": True, "data": {"version": "t"}}
    g = eco.build_graph(root=tmp_path, http_get=fake_get)
    assert g["balance"]["critical_ok"] is True
    assert g["balance"]["score"] >= 70
    assert (tmp_path / "docs" / "ECOSYSTEM_GRAPH.md").is_file()
    assert "生态平衡" in eco.brief(tmp_path)


def test_ecosystem_task(monkeypatch):
    from dgtf_super_agent.src import ecosystem as eco
    monkeypatch.setattr(eco, "build_graph", lambda: {
        "balance": {"score": 90, "status": "balanced", "nodes_ok": 10,
                    "nodes_total": 10, "critical_ok": True, "pending": 0,
                    "guard_ok": True, "anomalies": []},
        "nodes": []})
    r = co.try_local_task("生态体检")
    assert r and r.get("ok")
    assert "生态体检" in r.get("answer", "")
