# -*- coding: utf-8 -*-
"""App SA 对话批量测试：真实 HTTP 链路 + 每案硬超时 + 期望断言。"""
import json, ssl, sys, time, urllib.request, urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = 'https://127.0.0.1:8765'
WORK = ROOT / 'dgtf_memory' / 'evals' / 'work'


def token():
    return (ROOT / 'dgtf_memory' / '.access_token').read_text(encoding='utf-8').strip()


def http_json(path, payload=None):
    t = token(); ctx = ssl._create_unverified_context()
    url = BASE + path + ('&' if '?' in path else '?') + 't=' + t
    data = json.dumps(payload).encode('utf-8') if payload is not None else None
    req = urllib.request.Request(url, data=data,
                                 headers={'Content-Type': 'application/json'},
                                 method='POST' if data is not None else 'GET')
    return json.loads(urllib.request.urlopen(req, context=ctx, timeout=30).read())


def cancel(sid):
    try:
        http_json('/api/agent/autonomous/cancel', {'session_id': sid})
    except Exception:
        pass


def chat(task, sid='', wall=60, client_timeout=75):
    t = token(); ctx = ssl._create_unverified_context()
    body = json.dumps({'task': task, 'max_steps': 3,
                       'max_wall_seconds': wall, 'session_id': sid}).encode('utf-8')
    req = urllib.request.Request(BASE + '/api/agent/autonomous/stream?t=' + t,
                                 data=body,
                                 headers={'Content-Type': 'application/json'},
                                 method='POST')
    fin = ''; nsid = sid; attempts = []; tools = []; errs = []; t0 = time.time()
    try:
        with urllib.request.urlopen(req, context=ctx, timeout=client_timeout) as r:
            for raw in r:
                line = raw.decode('utf-8', 'replace').strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except Exception:
                    continue
                ty = ev.get('type')
                if ty == 'final':
                    fin = str(ev.get('text') or '')
                elif ty == 'session':
                    nsid = str(ev.get('session_id') or sid)
                elif ty == 'dispatch_attempt':
                    attempts.append(str(ev.get('backend') or ''))
                elif ty in ('tool_call', 'tool_result', 'action'):
                    tools.append(ty + ':' + str(ev.get('tool') or ev.get('action') or ''))
                elif ty == 'error':
                    errs.append(str(ev.get('error') or '')[:200])
    except Exception as exc:
        errs.append('%s: %s' % (type(exc).__name__, str(exc)[:160]))
        cancel(nsid)
    return {'final': fin, 'sid': nsid, 'attempts': attempts,
            'tools': tools, 'errors': errs,
            'elapsed': round(time.time() - t0, 1)}


def expect(name, r):
    a = r['final']
    if name == 'hello':
        return bool(a) and len(a) < 220 and '巡检' not in a and 'merge_sort' not in a
    if name == 'capability':
        return ('真实工具' in a) or ('文件与代码' in a)
    if name == 'emotion':
        # 语义断言：有人味回复且不出现 AI 腔/研究结论/拒答
        return bool(a) and len(a) >= 8 and not any(
            k in a for k in ('作为一个AI', '研究结论', '我无法访问',
                             '根据资料', '抱歉，我无法'))
    if name == 'quicksort':
        return any(k in a for k in ('递归', 'O(n log n)', 'nlogn', '分治'))
    if name == 'math':
        return '56088' in a
    if name == 'profile_set':
        return bool(a)
    if name == 'profile_recall':
        return '小周' in a
    if name == 'write':
        p = WORK / 'hello3.txt'
        return p.is_file() and p.read_text(encoding='utf-8').strip().startswith('hi')
    if name == 'read':
        return 'hi' in a.lower()
    if name == 'repo_status':
        return len(a) > 10 and any(k in a for k in ('分支', '仓库', 'git', '文件', '状态', '项目'))
    if name == 'list_files':
        return any(k in a for k in ('index.html', 'server.py', 'app.js', 'dgtf_app'))
    if name == 'goal':
        return ('目标' in a) or ('goal' in a.lower())
    if name == 'fetch':
        return len(a) > 10
    return bool(a)


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    (WORK / 'hello3.txt').unlink(missing_ok=True)
    ca = chat('我叫小周，记一下，之后就这么叫我')
    cb = chat('我叫什么名字？')
    cases = [
        ('hello', '你好', ''),
        ('capability', '你能做什么？', ''),
        ('emotion', '今天有点累', ''),
        ('quicksort', '解释一下快速排序的递归原理', ''),
        ('math', '123 乘 456 等于多少？只给数字', ''),
        ('profile_recall', '我叫什么名字？', ''),
        ('write', '写一个 hello3.txt 文件，内容 hi', ''),
        ('read', '读一下 hello3.txt 文件，告诉我里面写了什么', ''),
        ('repo_status', '帮我看下当前项目的仓库状态', ''),
        ('list_files', '列一下 dgtf_app 目录下有哪些主要文件', ''),
        ('goal', '帮我创建一个目标：读 README 并写三条笔记', ''),
        ('fetch', '抓取 https://httpbin.org/html 并告诉我页面标题', ''),
    ]
    rows = []
    t0 = time.time()
    for name, task, sid in cases:
        r = chat(task, sid)
        ok = expect(name, r)
        rows.append({'case': name, 'task': task, 'ok': ok,
                     'elapsed': r['elapsed'], 'attempts': r['attempts'],
                     'tools': r['tools'][:8], 'errors': r['errors'],
                     'final': r['final'][:500]})
        print('%-14s ok=%-5s %5.1fs attempts=%s'
              % (name, ok, r['elapsed'], r['attempts']), flush=True)
    passed = sum(1 for x in rows if x['ok'])
    out = {'schema': 'dgtf.sa_chat_battery.v1',
           'ts': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'n': len(rows), 'pass': passed,
           'elapsed_s': round(time.time() - t0, 1), 'rows': rows}
    fp = ROOT / 'docs' / 'reports' / ('sa_chat_battery_' + time.strftime('%Y%m%d_%H%M%S') + '.json')
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print('RESULT', passed, '/', len(rows), 'out=', fp, flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())