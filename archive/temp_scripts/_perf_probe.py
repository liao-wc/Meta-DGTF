# -*- coding: utf-8 -*-
"""app/引擎关键链路延迟采样。"""
import json, time, urllib.request, urllib.parse
B = 'http://127.0.0.1:8765'
def get(path, timeout=60):
    t = time.time()
    with urllib.request.urlopen(B + path, timeout=timeout) as r:
        d = json.loads(r.read().decode('utf-8'))
    return round((time.time() - t) * 1000, 1), d
rows = []
for name, path in [
    ('health', '/api/health'),
    ('consistency', '/api/consistency'),
    ('project_context', '/api/project/context?q=' + urllib.parse.quote('元DGTF 四层 EML 调度')),
    ('dsh_chats', '/api/dsh/chats'),
    ('quality_2m', '/api/quality/20261021_155104_950be7'),
    ('schedule_policy', '/api/schedule/policy'),
    ('llm_status', '/api/schedule/llm/status'),
]:
    try:
        ms, d = get(path)
        rows.append({'name': name, 'ms': ms, 'ok': bool(d.get('ok', True))})
    except Exception as e:
        rows.append({'name': name, 'ms': None, 'ok': False, 'error': str(e)})
for x in rows:
    print(x)
print(json.dumps(rows, ensure_ascii=False))
