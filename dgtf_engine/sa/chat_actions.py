# -*- coding: utf-8 -*-
"""对话里的简单文件动作：确定性解析 + 直接调用工具，不依赖 LLM 工具循环。"""
from __future__ import annotations

import os
import re
from pathlib import Path

_EXTS = 'txt|md|json|py|csv|log|html|yaml|yml|toml|ini'
_WRITE = re.compile(
    r'(?:帮我)?(?:写|创建|新建)(?:一个|个|一份)?(?:文件)?\s*[：:]?\s*'
    r'([^\s，,。]+\.(?:%s))(?:\s*文件)?\s*[，,;；]?\s*'
    r'(?:内容(?:是)?|写入|写)\s*[：:]?\s*(.+)$' % _EXTS, re.S)
_APPEND = re.compile(
    r'(?:把|给)?\s*([^\s，,。]+\.(?:%s))\s*(?:文件)?\s*'
    r'(?:追加|添加|写入|加上|加一行)\s*(?:一行|内容|一行内容)?\s*[：:]?\s*(.+)$'
    % _EXTS, re.S)
_READ = re.compile(
    r'(?:帮我)?(?:读|读取|看一下|看看)\s*(?:一下)?(?:文件)?\s*[：:]?\s*'
    r'([^\s，,。]+\.(?:%s))' % _EXTS)


def _clean_path(name):
    n = str(name or '').strip().strip('"\'')
    if not n or len(n) > 200 or '..' in n:
        return ''
    if n.startswith(('/', '\\')) or re.match(r'^[A-Za-z]:', n):
        return ''
    return n


def _read_text(name):
    from dgtf_super_agent.src.agent_loop import _exec_tool
    for cand in (name, 'dgtf_memory/evals/work/' + name):
        r = _exec_tool('read_file', {'path': cand})
        if r.get('ok'):
            lines = r.get('lines') or []
            text = '\n'.join(str(x) for x in lines) if isinstance(lines, list) else str(lines)
            return r, text
    return r, ''


def simple_file_action(task: str):
    '返回 {ok,answer,tool,path,evidence} 或 None。'
    t = str(task or '').strip()
    if not t or len(t) > 500:
        return None
    m = _WRITE.search(t)
    if m:
        name = _clean_path(m.group(1))
        content = str(m.group(2) or '').strip()
        if content.endswith(('。', '.')) and len(content) > 1:
            content = content[:-1].rstrip()
        if not name or not content or len(content) > 2000:
            return None
        from dgtf_super_agent.src.agent_loop import _exec_tool
        r = _exec_tool('write_file', {'path': name, 'content': content,
                                      'force': True})
        if not r.get('ok'):
            return {'ok': False, 'tool': 'write_file',
                    'answer': '写文件失败了：%s' % str(r.get('error') or '未知错误')[:200],
                    'evidence': [{'type': 'write_file', 'ok': False}]}
        rel = str(r.get('path') or name)
        _remember_file(rel)
        return {'ok': True, 'tool': 'write_file', 'path': rel,
                'answer': '写好了，文件在 %s，内容是：%s' % (rel, content),
                'evidence': [{'type': 'write_file', 'ok': True, 'path': rel}]}
    ma = _APPEND.search(t)
    if ma:
        aname = _clean_path(ma.group(1))
        acontent = str(ma.group(2) or '').strip()
        if acontent.endswith(('。', '.')) and len(acontent) > 1:
            acontent = acontent[:-1].rstrip()
        if aname and acontent and len(acontent) <= 2000:
            from dgtf_super_agent.src.agent_loop import _exec_tool
            ar = _exec_tool('append_file', {'path': aname,
                                            'content': acontent + '\n'})
            if ar.get('ok'):
                arel = str(ar.get('path') or aname)
                return {'ok': True, 'tool': 'append_file', 'path': arel,
                        'answer': '已在 %s 末尾追加：%s' % (arel, acontent),
                        'evidence': [{'type': 'append_file', 'ok': True,
                                      'path': arel}]}
            return {'ok': False, 'tool': 'append_file',
                    'answer': '追加失败：%s' % str(ar.get('error') or '')[:200],
                    'evidence': [{'type': 'append_file', 'ok': False}]}
    m = _READ.search(t)
    if m:
        name = _clean_path(m.group(1))
        if not name:
            return None
        r, text = _read_text(name)
        if not r.get('ok'):
            return {'ok': False, 'tool': 'read_file',
                    'answer': '读不到 %s：%s' % (name, str(r.get('error') or '文件不存在')[:200]),
                    'evidence': [{'type': 'read_file', 'ok': False}]}
        if len(text) > 1500:
            text = text[:1500] + '…'
        rel = str(r.get('path') or name)
        _remember_file(rel)
        return {'ok': True, 'tool': 'read_file', 'path': rel,
                'answer': '读到了，%s 的内容是：\n%s' % (rel, text or '(空文件)'),
                'evidence': [{'type': 'read_file', 'ok': True, 'path': rel}]}
    return None


__all__ = ['simple_file_action', 'simple_task_action']

_GOAL_CREATE = re.compile(
    r'(?:帮我)?(?:创建|新建|建|设)(?:一个|个)?(?:长期)?目标\s*[：:]?\s*(.+)')
_GOAL_LIST = re.compile(r'目标')


def _is_goal_list(t: str) -> bool:
    return ('目标' in t and any(k in t for k in (
        '看看', '查看', '列出', '列一下', '有什么', '我的', '当前', '现有',
        '进度', '哪些')))
_STATUS = re.compile(r'(项目|仓库|系统|App|应用)\s*(?:的)?\s*(状态|健康)')


def _goal_action(task: str):
    t = str(task or '').strip()
    m = _GOAL_CREATE.search(t)
    if m:
        title = str(m.group(1) or '').strip()[:120]
        if not title:
            return None
        try:
            from dgtf_super_agent.src.agent_goals import create_goal
            c = create_goal(title, steps=[{'text': title, 'verify': ''}])
            g = (c or {}).get('goal') or {}
            if not c.get('ok'):
                return {'ok': False, 'tool': 'goal_create',
                        'answer': '目标没建成：%s' % str(c.get('error') or '未知')[:200],
                        'evidence': [{'type': 'goal_create', 'ok': False}]}
            gid = str(g.get('id') or '')
            return {'ok': True, 'tool': 'goal_create', 'goal_id': gid,
                    'answer': '目标建好了：%s（id %s）。要开始推进就说“跑这个目标”。'
                              % (title, gid),
                    'evidence': [{'type': 'goal_create', 'ok': True,
                                  'goal_id': gid}]}
        except Exception as exc:
            return {'ok': False, 'tool': 'goal_create',
                    'answer': '目标创建失败：%s' % str(exc)[:200],
                    'evidence': [{'type': 'goal_create', 'ok': False}]}
    if _is_goal_list(t):
        try:
            from dgtf_super_agent.src.agent_goals import list_goals
            d = list_goals('') or {}
            goals = d.get('goals') or []
            if not goals:
                return {'ok': True, 'tool': 'goal_list',
                        'answer': '现在还没有目标。想建一个就说“帮我创建一个目标：……”。',
                        'evidence': [{'type': 'goal_list', 'ok': True, 'n': 0}]}
            lines = ['现在有 %d 个目标：' % len(goals)]
            for g in goals[:5]:
                lines.append('- %s（%s，%d 步）' % (
                    str(g.get('title') or '')[:60],
                    str(g.get('status') or ''),
                    len(g.get('steps') or [])))
            return {'ok': True, 'tool': 'goal_list', 'answer': '\n'.join(lines),
                    'evidence': [{'type': 'goal_list', 'ok': True,
                                  'n': len(goals)}]}
        except Exception as exc:
            return {'ok': False, 'tool': 'goal_list',
                    'answer': '读目标失败：%s' % str(exc)[:200],
                    'evidence': [{'type': 'goal_list', 'ok': False}]}
    return None


def _status_action(task: str):
    m = _STATUS.search(str(task or ''))
    if not m:
        return None
    kind = m.group(1)
    try:
        from dgtf_super_agent.src.agent_loop import _exec_tool
        if kind in ('系统', 'App', '应用'):
            r = _exec_tool('system_status', {})
            label = '系统'
        else:
            r = _exec_tool('repo_status', {})
            label = '项目'
        if not r.get('ok'):
            return {'ok': False, 'tool': 'system_status' if label == '系统' else 'repo_status',
                    'answer': '%s状态读取失败：%s' % (label, str(r.get('error') or '')[:200]),
                    'evidence': [{'type': 'status', 'ok': False}]}
        if label == '系统':
            _app = r.get('app') or {}
            _bal = r.get('balance') or {}
            body = 'App %s，警告 %d 个，余额 ¥%s，pending=%s' % (
                _app.get('version') or '?',
                len(r.get('warnings') or []),
                _bal.get('amount_cny'), r.get('pending'))
        else:
            keep = []
            for k in ('branch', 'last_commit', 'dirty_files', 'dirty_sample'):
                if k in r and r.get(k) not in (None, ''):
                    keep.append('%s=%s' % (k, r.get(k)))
            body = '；'.join(keep)[:500] or '已读取'
        return {'ok': True, 'tool': 'status',
                'answer': '%s状态：%s。' % (label, body),
                'evidence': [{'type': 'status', 'ok': True}]}
    except Exception as exc:
        return {'ok': False, 'tool': 'status',
                'answer': '状态读取失败：%s' % str(exc)[:200],
                'evidence': [{'type': 'status', 'ok': False}]}




_KNOWN_DIRS = ("dgtf_app", "dgtf_super_agent", "dgtf_engine", "scripts",
               "docs", "tmp", "dgtf_memory", "projects", "configs")
_LIST_INTENT = ("列一下", "列出", "列个", "有哪些文件", "目录下",
                "文件夹下", "看看目录", "查看目录")


def _list_action(task: str):
    t = str(task or '').strip()
    if not any(k in t for k in _LIST_INTENT):
        return None
    target = '.'
    for d in _KNOWN_DIRS:
        if d in t:
            target = d
            break
    else:
        _dm = re.search(r'([A-Za-z0-9_./\\-]{2,60})\s*(?:目录|文件夹)', t)
        if _dm and _dm.group(1) not in _KNOWN_DIRS:
            target = _dm.group(1)
    try:
        from dgtf_super_agent.src.agent_loop import _exec_tool
        r = _exec_tool('list_files', {'path': target, 'max': 60})
        if not r.get('ok'):
            return {'ok': False, 'tool': 'list_files',
                    'answer': '列目录失败：%s' % str(r.get('error') or '')[:200],
                    'evidence': [{'type': 'list_files', 'ok': False}]}
        entries = r.get('entries') or []
        _skip = {'__pycache__', '.git', 'node_modules', '.venv', 'cache'}
        _files = [e for e in entries
                  if not e.get('dir') and str(e.get('name')) not in _skip
                  and not str(e.get('name')).startswith('.')]
        _dirs = [e for e in entries
                 if e.get('dir') and str(e.get('name')) not in _skip
                 and not str(e.get('name')).startswith('.')]
        _all = [str(e.get('name')) for e in _files]
        _key = [k for k in ('server.py', 'index.html', 'app.js',
                            'agent_console.py', 'README.md')
                if k in _all]
        _pick = []
        for x in _all[:18] + [k for k in _key if k not in _all[:18]]:
            if x not in _pick:
                _pick.append(x)
        names = _pick
        more = ('…（共 %d 个文件、%d 个目录）'
                % (len(_files), len(_dirs))) if len(_all) > len(_pick) else ''
        return {'ok': True, 'tool': 'list_files',
                'answer': '%s 目录下有：%s%s' % (r.get('path') or target,
                                                '、'.join(names), more),
                'evidence': [{'type': 'list_files', 'ok': True,
                              'n': len(entries)}]}
    except Exception as exc:
        return {'ok': False, 'tool': 'list_files',
                'answer': '列目录失败：%s' % str(exc)[:200],
                'evidence': [{'type': 'list_files', 'ok': False}]}




_SEARCH_WORD = ('搜索', '查找', '找一下', '搜一下', 'grep', '查一下')


def _search_action(task: str):
    t = str(task or '').strip()
    if not any(k in t for k in _SEARCH_WORD):
        return None
    pat = ''
    mq = re.search(r'[“"\']([^”"\']{2,60})[”"\']', t)
    if mq:
        pat = mq.group(1).strip()
    if not pat:
        m = re.search(r'(?:搜索|查找|找一下|搜一下|grep|查一下)\s*[：:]?\s*'
                      r'([A-Za-z0-9_./-]{2,60})', t)
        if m:
            pat = m.group(1).strip()
    if not pat:
        return None
    if pat in ('这个模块', '模块', '文件', '代码', '一下', '项目'):
        return None
    try:
        from dgtf_super_agent.src.agent_loop import _exec_tool
        r = _exec_tool('search_code', {'pattern': pat,
                                       'path': 'dgtf_super_agent/src',
                                       'include': '*.py', 'max': 20,
                                       'scan_timeout': 3.0})
        if not (r.get('matches') or []):
            r = _exec_tool('search_code', {'pattern': pat, 'path': '.',
                                           'include': '*.py', 'max': 20,
                                           'scan_timeout': 3.0})
        if not r.get('ok'):
            return {'ok': False, 'tool': 'search_code',
                    'answer': '搜索失败：%s' % str(r.get('error') or '')[:200],
                    'evidence': [{'type': 'search_code', 'ok': False}]}
        hits = r.get('matches') or []
        if not hits:
            _note = '（扫描有上限）' if r.get('truncated') else ''
            return {'ok': True, 'tool': 'search_code',
                    'answer': '我搜索了「%s」，没有找到匹配。%s' % (pat, _note),
                    'evidence': [{'type': 'search_code', 'ok': True, 'n': 0}]}
        lines = ['我在项目里搜索「%s」，找到 %d 处：' % (pat, len(hits))]
        for h in hits[:8]:
            lines.append('- %s:%s  %s' % (h.get('path'), h.get('line'),
                                          str(h.get('text'))[:100]))
        return {'ok': True, 'tool': 'search_code',
                'answer': '\n'.join(lines),
                'evidence': [{'type': 'search_code', 'ok': True,
                              'n': len(hits)}]}
    except Exception as exc:
        return {'ok': False, 'tool': 'search_code',
                'answer': '搜索失败：%s' % str(exc)[:200],
                'evidence': [{'type': 'search_code', 'ok': False}]}




_MATH_HINT = ('等于多少', '算一下', '计算', '多少', '等于几', '求值')


def _safe_eval(expr: str):
    import ast
    import operator as op
    _ops = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul,
            ast.Div: op.truediv, ast.Pow: op.pow, ast.Mod: op.mod,
            ast.USub: op.neg, ast.UAdd: op.pos}
    node = ast.parse(expr, mode='eval').body
    def _ev(n):
        if isinstance(n, ast.Constant):
            if isinstance(n.value, (int, float)):
                return n.value
            raise ValueError('bad_const')
        if isinstance(n, ast.BinOp) and type(n.op) in _ops:
            return _ops[type(n.op)](_ev(n.left), _ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _ops:
            return _ops[type(n.op)](_ev(n.operand))
        raise ValueError('bad_expr')
    return _ev(node)


def _calc_action(task: str):
    t = str(task or '').strip()
    if not any(k in t for k in _MATH_HINT):
        return None
    _low = t.lower()
    if '__' in _low or any(k in _low for k in (
            'import', 'eval(', 'exec(', 'system(', '__')):
        return None
    s = (t.replace('乘以', '*').replace('乘', '*').replace('×', '*')
          .replace('除以', '/').replace('除', '/').replace('÷', '/')
          .replace('加', '+').replace('减', '-'))
    import re as _re
    m = _re.search(r'[-+*/().0-9][-+*/().0-9\s]{2,80}', s)
    if not m:
        return None
    expr = m.group(0).strip()
    if not _re.fullmatch(r'[-+*/().0-9\s]+', expr):
        return None
    if not any(ch.isdigit() for ch in expr):
        return None
    try:
        val = _safe_eval(expr)
    except Exception:
        return None
    if isinstance(val, float) and abs(val - round(val)) < 1e-9:
        val = int(round(val))
    elif isinstance(val, float):
        val = round(val, 6)
    only_num = '只给数字' in t or '只回数字' in t or '只输出数字' in t
    ans = str(val) if only_num else '%s = %s' % (expr, val)
    return {'ok': True, 'tool': 'calculator',
            'answer': ans,
            'evidence': [{'type': 'calculator', 'ok': True,
                          'expr': expr, 'value': val}]}




_TIME_WORDS = ('今天几号', '今天日期', '今天星期', '现在几点', '当前时间',
               '几月几号', '今天多少号', '今天是几号', '星期几', '日期')

_DELETE_RE = re.compile(
    r'删除\s*([^\s，,。]+\.(?:%s))' % _EXTS)


def _time_action(task: str):
    t = str(task or '')
    if not any(k in t for k in _TIME_WORDS):
        return None
    import datetime as _dt
    now = _dt.datetime.now()
    _wd = ('星期一', '星期二', '星期三', '星期四', '星期五', '星期六', '星期日')
    if '星期' in t or '周几' in t or '礼拜' in t:
        ans = '今天是 %d年%d月%d日，%s。' % (now.year, now.month, now.day,
                                            _wd[now.weekday()])
    elif '几点' in t or '时间' in t:
        ans = '现在是 %d年%d月%d日 %02d:%02d。' % (
            now.year, now.month, now.day, now.hour, now.minute)
    else:
        ans = '今天是 %d年%d月%d日，%s。' % (now.year, now.month, now.day,
                                            _wd[now.weekday()])
    return {'ok': True, 'tool': 'clock', 'answer': ans,
            'evidence': [{'type': 'clock', 'ok': True}]}


TRASH_DIR = Path(os.environ.get("SA_CHAT_TRASH", "") or
                 (Path(__file__).resolve().parents[2] /
                  "dgtf_memory" / "trash"))
TRASH_MANIFEST = TRASH_DIR / "manifest.jsonl"


def _work_file(name):
    from dgtf_super_agent.src.agent_loop import WORK_ROOT
    try:
        p = (WORK_ROOT / str(name)).resolve()
        root = WORK_ROOT.resolve()
    except Exception:
        return None
    if not (str(p).startswith(str(root) + os.sep)):
        return None
    return p


def _delete_guard(task: str):
    import json as _json
    import shutil as _sh
    import time as _t
    t = str(task or '')
    m = _DELETE_RE.search(t)
    if not m:
        return None
    name = m.group(1)
    p = _work_file(name)
    if p is None:
        return {'ok': False, 'tool': 'trash',
                'answer': '聊天里只允许把工作区文件移到回收站；这个路径不行。',
                'evidence': [{'type': 'trash', 'ok': False}]}
    confirmed = ('确认删除' in t) or ('确认' in t and '删除' in t)
    if not confirmed:
        if not p.is_file():
            return {'ok': False, 'tool': 'trash',
                    'answer': '没找到 %s，可能已经不在工作区。' % name,
                    'evidence': [{'type': 'trash', 'ok': False}]}
        return {'ok': True, 'tool': 'trash',
                'answer': '要删 %s 吗？我会把它移到回收站，之后可以恢复。'
                          '回复“确认删除 %s”。' % (name, name),
                'evidence': [{'type': 'trash', 'ok': True,
                              'confirm_required': True}]}
    if not p.is_file():
        return {'ok': False, 'tool': 'trash',
                'answer': '没找到 %s，无法删除。' % name,
                'evidence': [{'type': 'trash', 'ok': False}]}
    try:
        TRASH_DIR.mkdir(parents=True, exist_ok=True)
        stamp = _t.strftime('%Y%m%d_%H%M%S')
        dst = TRASH_DIR / (stamp + '_' + p.name)
        _sh.move(str(p), str(dst))
        row = {'ts': _t.strftime('%Y-%m-%dT%H:%M:%S'),
               'name': p.name, 'from': str(p), 'to': str(dst)}
        with TRASH_MANIFEST.open('a', encoding='utf-8') as f:
            f.write(_json.dumps(row, ensure_ascii=False) + '\n')
        return {'ok': True, 'tool': 'trash',
                'answer': '已把 %s 移到回收站（%s），可以恢复。'
                          % (p.name, dst.name),
                'evidence': [{'type': 'trash', 'ok': True,
                              'trash': str(dst)}]}
    except Exception as exc:
        return {'ok': False, 'tool': 'trash',
                'answer': '移到回收站失败：%s' % str(exc)[:200],
                'evidence': [{'type': 'trash', 'ok': False}]}


def _restore_action(task: str):
    import json as _json
    import shutil as _sh
    t = str(task or '')
    if not any(k in t for k in ('恢复', '还原')):
        return None
    _has_name = bool(re.search(r'\.(?:%s)' % _EXTS, t))
    if not (_has_name or any(k in t for k in ('删除', '回收站', '文件'))):
        return None
    try:
        rows = []
        if TRASH_MANIFEST.is_file():
            for ln in TRASH_MANIFEST.read_text(encoding='utf-8').splitlines():
                try:
                    rows.append(_json.loads(ln))
                except Exception:
                    pass
        if not rows:
            return {'ok': False, 'tool': 'restore',
                    'answer': '回收站是空的，没有可恢复的文件。',
                    'evidence': [{'type': 'restore', 'ok': False}]}
        import re as _re2
        _nm = _re2.search(r'恢复\s*([^\s，,。]+\.(?:%s))' % _EXTS, t)
        _want = _nm.group(1) if _nm else ''
        for row in reversed(rows):
            if _want and str(row.get('name') or '') != _want:
                continue
            src = Path(str(row.get('to') or ''))
            dst = Path(str(row.get('from') or ''))
            if src.is_file() and not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                _sh.move(str(src), str(dst))
                return {'ok': True, 'tool': 'restore',
                        'answer': '已恢复 %s 到原位置。' % dst.name,
                        'evidence': [{'type': 'restore', 'ok': True,
                                      'path': str(dst)}]}
        return {'ok': False, 'tool': 'restore',
                'answer': '回收站里有记录，但原路径已被占用或文件缺失，未恢复。',
                'evidence': [{'type': 'restore', 'ok': False}]}
    except Exception as exc:
        return {'ok': False, 'tool': 'restore',
                'answer': '恢复失败：%s' % str(exc)[:200],
                'evidence': [{'type': 'restore', 'ok': False}]}




_COPY_RE = re.compile(
    r'(?:把|将)?\s*([^\s，,。]+\.(?:%s))\s*(?:文件)?\s*'
    r'(?:复制|拷贝)\s*(?:到|为|成)\s*([^\s，,。]+\.(?:%s))'
    % (_EXTS, _EXTS))
_MOVE_RE = re.compile(
    r'(?:把|将)?\s*([^\s，,。]+\.(?:%s))\s*(?:文件)?\s*'
    r'(?:移动到|移到|重命名|移动)\s*(?:到|为|成)?\s*'
    r'([^\s，,。]+\.(?:%s))' % (_EXTS, _EXTS))




_ROOT = Path(__file__).resolve().parents[2]
_URL_RE = re.compile(r'https?://[^\s，。；;]+')
_BROWSER_HINTS = ("打开", "访问", "抓取", "看看", "网页", "页面", "标题",
                  "渲染", "浏览器")
_CLICK_RE = re.compile(
    r'(?:点击|点一下|点)\s*[：:]?\s*["“]?([^"”\s，。]{1,30})')
_TYPE_RE = re.compile(
    r'输入\s*[：:]?\s*["“]?([^"”\s，。]{1,40})')
_IMG_RE = re.compile(
    r'([A-Za-z]:[\\/][^\s，。]+\.(?:png|jpg|jpeg|webp)'
    r'|[^\s，。]+\.(?:png|jpg|jpeg|webp))', re.I)
_VISION_HINTS = ("图里", "这张图", "图片", "截图", "识别", "描述", "看图",
                 "ocr", "文字")




_DESKTOP_WORDS = ('桌面', '窗口', '前台窗口', '当前窗口', '应用窗口')


def _desktop_action(task: str):
    t = str(task or '').strip()
    if not any(k in t for k in _DESKTOP_WORDS):
        return None
    _LIST_WORDS = ('哪些窗口', '开了什么', '窗口列表', '列一下窗口', '列出窗口',
                   '有什么窗口', '看看窗口', '看看桌面', '窗口有')
    if any(k in t for k in _LIST_WORDS):
        pass
    elif '读' in t or '看看' in t or '文字' in t or '内容' in t:
        # 读取窗口文本：只读操作，不点击、不输入。
        hint = ''
        m = re.search(r'窗口\s*[：:]\s*[“"]?([^"”\s，。]{2,40})', t)
        if m:
            hint = m.group(1)
        if not hint:
            mq = re.search(r'[“"]([^"”]{2,40})[”"]', t)
            if mq:
                hint = mq.group(1)
        if not hint:
            # 没点名窗口就读前台窗口，而不是失败。
            try:
                import uiautomation as _auto
                _fg = _auto.GetForegroundControl()
                hint = str(getattr(_fg, 'Name', '') or '')
            except Exception:
                hint = ''
        if not hint:
            return None
        from dgtf_super_agent.src.agent_loop import _exec_tool_timed
        r = _exec_tool_timed('desktop_uia_read', {'window': hint})
        if not r.get('ok'):
            return {'ok': False, 'tool': 'desktop_uia_read',
                    'answer': '读取窗口失败：%s' % str(r.get('error') or '')[:200],
                    'evidence': [{'type': 'desktop_uia_read', 'ok': False}]}
        texts = [str(x) for x in (r.get('texts') or []) if str(x).strip()]
        if not texts:
            return {'ok': True, 'tool': 'desktop_uia_read',
                    'answer': '窗口「%s」里没有读到文字。' % (r.get('window') or ''),
                    'evidence': [{'type': 'desktop_uia_read', 'ok': True}]}
        return {'ok': True, 'tool': 'desktop_uia_read',
                'answer': '窗口「%s」里的文字：%s' % (
                    r.get('window') or '', '；'.join(texts[:12])[:800]),
                'evidence': [{'type': 'desktop_uia_read', 'ok': True}]}
    # 列窗口：只读。
    try:
        from dgtf_super_agent.src import desktop_uia as _du
        wins = _du._windows()
        names = []
        for w in wins:
            try:
                n = str(w.Name or '').strip()
            except Exception:
                n = ''
            if n and n not in names:
                names.append(n)
        if not names:
            return {'ok': True, 'tool': 'desktop_uia_windows',
                    'answer': '没有读到可见窗口。',
                    'evidence': [{'type': 'desktop_uia_windows', 'ok': True,
                                  'n': 0}]}
        return {'ok': True, 'tool': 'desktop_uia_windows',
                'answer': '当前桌面上有 %d 个窗口：%s' % (
                    len(names), '、'.join(names[:12])),
                'evidence': [{'type': 'desktop_uia_windows', 'ok': True,
                              'n': len(names)}]}
    except Exception as exc:
        return {'ok': False, 'tool': 'desktop_uia_windows',
                'answer': '列窗口失败：%s' % str(exc)[:200],
                'evidence': [{'type': 'desktop_uia_windows', 'ok': False}]}


def _browser_action(task: str):
    t = str(task or '').strip()
    m = _URL_RE.search(t)
    if not m or not any(k in t for k in _BROWSER_HINTS):
        return None
    url = m.group(0).rstrip(').,，。')
    from dgtf_super_agent.src.agent_loop import _exec_tool_timed
    if '点击' in t or '输入' in t:
        steps = []
        mt = _TYPE_RE.search(t)
        if mt:
            steps.append({'action': 'type', 'selector': 'input',
                          'text': mt.group(1)})
        mc = _CLICK_RE.search(t)
        if not mc:
            return None
        steps.append({'action': 'click', 'text_contains': mc.group(1)})
        steps.append({'action': 'wait', 'seconds': 0.8})
        if any(k in t for k in ('新标签', '新页面', '新窗口')):
            steps += [{'action': 'switch_tab', 'index': 1},
                      {'action': 'wait', 'seconds': 0.5},
                      {'action': 'probe', 'selector': 'h1'}]
        r = _exec_tool_timed('browser_sequence', {'url': url,
                                                 'steps': steps})
        if not r.get('ok'):
            return {'ok': False, 'tool': 'browser_sequence',
                    'answer': '浏览器操作失败：%s' % str(r.get('error') or '')[:200],
                    'evidence': [{'type': 'browser_sequence', 'ok': False}]}
        probes = r.get('probes') or []
        extra_txt = str((probes[0] or {}).get('text') or '') if probes else ''
        ans = '点击完成，当前标题是「%s」。' % (r.get('title') or '')
        if extra_txt:
            ans += ' 新标签里是：%s' % extra_txt[:300]
        elif r.get('text'):
            ans += ' 页面内容：%s' % str(r.get('text'))[:300]
        return {'ok': True, 'tool': 'browser_sequence', 'answer': ans,
                'evidence': [{'type': 'browser_sequence', 'ok': True}]}
    # 普通页面先用轻量 web_fetch（快 2-4s，标题更完整）；
    # 只有需要渲染/登录/表单等才动 Selenium。
    _need_browser = (any(k in t for k in ('浏览器', '渲染', '登录', '表单',
                                          '页面脚本', '动态加载'))
                     or any(h in url for h in ('127.0.0.1', 'localhost',
                                               '[::1]')))
    _tool_name = 'browser_fetch'
    r = None
    if not _need_browser:
        r = _exec_tool_timed('web_fetch', {'url': url})
        if r.get('ok') and str(r.get('text') or '').strip():
            _tool_name = 'web_fetch'
        else:
            r = None
    if r is None:
        r = _exec_tool_timed('browser_fetch', {'url': url, 'scroll': 1})
        _tool_name = 'browser_fetch'
    if not r.get('ok'):
        return {'ok': False, 'tool': 'browser_fetch',
                'answer': '打开页面失败：%s' % str(r.get('error') or '')[:200],
                'evidence': [{'type': 'browser_fetch', 'ok': False}]}
    ans = '打开了 %s，标题是「%s」。' % (url, r.get('title') or '')
    if r.get('text'):
        ans += ' 内容摘要：%s' % str(r.get('text'))[:500]
    return {'ok': True, 'tool': _tool_name, 'answer': ans,
            'evidence': [{'type': _tool_name, 'ok': True, 'url': url}]}


def _vision_action(task: str):
    t = str(task or '').strip()
    if not any(k in t.lower() for k in _VISION_HINTS):
        return None
    m = _IMG_RE.search(t)
    if not m:
        return None
    p = Path(m.group(1))
    if not p.is_absolute():
        p = _ROOT / p
    if not p.is_file():
        return None
    _want_ocr = any(k in t.lower() for k in ('文字', 'ocr', '识别'))
    from dgtf_super_agent.src import vision as _vi
    if _want_ocr:
        import threading as _th
        box = {}
        def _ocr_run():
            try:
                box['r'] = _vi.ocr_image(str(p))
            except Exception as exc:
                box['r'] = {'ok': False, 'error': str(exc)[:200]}
        th = _th.Thread(target=_ocr_run, daemon=True)
        th.start(); th.join(25.0)
        r = box.get('r') or {'ok': False, 'error': 'ocr_timeout'}
        if r.get('ok') and r.get('text'):
            return {'ok': True, 'tool': 'vision_ocr',
                    'answer': '我 OCR 了一下这张图，识别到：%s'
                              % str(r.get('text'))[:800],
                    'evidence': [{'type': 'vision_ocr', 'ok': True,
                                  'path': str(p)}]}
        return {'ok': False, 'tool': 'vision_ocr',
                'answer': 'OCR 失败：%s' % str(r.get('error') or '')[:200],
                'evidence': [{'type': 'vision_ocr', 'ok': False}]}
    prompt = '用一两句话描述这张图片'
    from dgtf_super_agent.src.agent_loop import _exec_tool_timed
    r = _exec_tool_timed('vision_describe', {'path': str(p),
                                            'prompt': prompt})
    txt = ''
    for k in ('text', 'description', 'answer', 'result'):
        if r.get(k):
            txt = str(r.get(k))
            break
    if r.get('ok') and txt:
        return {'ok': True, 'tool': 'vision_describe',
                'answer': '我看了一下这张图：%s' % txt[:800],
                'evidence': [{'type': 'vision_describe', 'ok': True,
                              'path': str(p)}]}
    # VLM 不可用/超时：退回 OCR，保证“看图”这条链路仍有真实结果。
    try:
        ocr = _vi.ocr_image(str(p))
    except Exception:
        ocr = {'ok': False}
    if ocr.get('ok') and ocr.get('text'):
        return {'ok': True, 'tool': 'vision_describe',
                'answer': '视觉模型暂时不可用，我退回了 OCR，识别到：%s'
                          % str(ocr.get('text'))[:800],
                'evidence': [{'type': 'vision_describe', 'ok': True,
                              'fallback': 'ocr'}]}
    return {'ok': False, 'tool': 'vision_describe',
            'answer': '看图失败：%s' % str(r.get('error') or '')[:200],
            'evidence': [{'type': 'vision_describe', 'ok': False}]}


def _fileop_action(task: str):
    import shutil as _sh
    t = str(task or '')
    m = _COPY_RE.search(t)
    if m:
        src = _work_file(m.group(1)); dst = _work_file(m.group(2))
        if src is None or dst is None or not src.is_file():
            return {'ok': False, 'tool': 'copy',
                    'answer': '复制失败：源文件不存在或路径不允许。',
                    'evidence': [{'type': 'copy', 'ok': False}]}
        if dst.exists():
            return {'ok': False, 'tool': 'copy',
                    'answer': '目标 %s 已存在，先换个名字或删掉它。' % dst.name,
                    'evidence': [{'type': 'copy', 'ok': False}]}
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            _sh.copy2(str(src), str(dst))
            _remember_file(str(dst))
            return {'ok': True, 'tool': 'copy',
                    'answer': '已复制 %s 到 %s。' % (src.name, dst.name),
                    'evidence': [{'type': 'copy', 'ok': True,
                                  'path': str(dst)}]}
        except Exception as exc:
            return {'ok': False, 'tool': 'copy',
                    'answer': '复制失败：%s' % str(exc)[:200],
                    'evidence': [{'type': 'copy', 'ok': False}]}
    m = _MOVE_RE.search(t)
    if m:
        src = _work_file(m.group(1)); dst = _work_file(m.group(2))
        if src is None or dst is None or not src.is_file():
            return {'ok': False, 'tool': 'move',
                    'answer': '移动失败：源文件不存在或路径不允许。',
                    'evidence': [{'type': 'move', 'ok': False}]}
        if dst.exists():
            return {'ok': False, 'tool': 'move',
                    'answer': '目标 %s 已存在，先换个名字。' % dst.name,
                    'evidence': [{'type': 'move', 'ok': False}]}
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            _sh.move(str(src), str(dst))
            _remember_file(str(dst))
            return {'ok': True, 'tool': 'move',
                    'answer': '已把 %s 移动到 %s。' % (src.name, dst.name),
                    'evidence': [{'type': 'move', 'ok': True,
                                  'path': str(dst)}]}
        except Exception as exc:
            return {'ok': False, 'tool': 'move',
                    'answer': '移动失败：%s' % str(exc)[:200],
                    'evidence': [{'type': 'move', 'ok': False}]}
    return None


_TRASH_LIST_WORDS = ('看看回收站', '回收站里', '回收站有', '回收站列表',
                     '查看回收站', '回收站中的', '回收站有什么')


def _trash_list_action(task: str):
    import json as _json
    t = str(task or '')
    if not any(k in t for k in _TRASH_LIST_WORDS):
        return None
    rows = []
    try:
        if TRASH_MANIFEST.is_file():
            for ln in TRASH_MANIFEST.read_text(encoding='utf-8').splitlines():
                try:
                    rows.append(_json.loads(ln))
                except Exception:
                    pass
    except Exception:
        rows = []
    if not rows:
        return {'ok': True, 'tool': 'trash_list',
                'answer': '回收站现在是空的。', 'evidence': [{'type': 'trash_list', 'ok': True, 'n': 0}]}
    lines = ['回收站里有 %d 个文件（最近 5 个）：' % len(rows)]
    for row in rows[-5:]:
        lines.append('- %s（%s）' % (str(row.get('name') or ''),
                                    str(row.get('ts') or '')[:19]))
    return {'ok': True, 'tool': 'trash_list', 'answer': '\n'.join(lines),
            'evidence': [{'type': 'trash_list', 'ok': True,
                          'n': len(rows)}]}


def _remember_file(rel: str):
    try:
        from .chat_context import load_profile, save_profile
        d = load_profile()
        d['last_file'] = str(rel)
        save_profile(d)
    except Exception:
        pass


def _summary_action(task: str):
    t = str(task or '')
    if not any(k in t for k in ('总结', '概括', '讲了什么', '内容是什么',
                                '上面那个文件', '这个文件')):
        return None
    if re.search(r'\.(?:%s)' % _EXTS, t):
        return None
    try:
        from .chat_context import load_profile
        name = str((load_profile() or {}).get('last_file') or '').strip()
    except Exception:
        name = ''
    if not name:
        return None
    r, text = _read_text(name)
    if not r.get('ok'):
        return None
    body = (text or '').strip()
    head = body[:300]
    lines = body.count('\n') + 1 if body else 0
    return {'ok': True, 'tool': 'summarize',
            'answer': '这个文件共 %d 行，主要内容是：\n%s' % (lines, head),
            'evidence': [{'type': 'summarize', 'ok': True, 'path': name}]}


def simple_task_action(task: str):
    for fn in (simple_file_action, _calc_action, _time_action,
               _fileop_action, _browser_action, _vision_action,
               _desktop_action,
               _delete_guard, _restore_action, _trash_list_action,
               _search_action, _list_action, _summary_action,
               _goal_action, _status_action):
        try:
            r = fn(task)
        except Exception:
            r = None
        if r:
            return r
    return None

