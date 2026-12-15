# -*- coding: utf-8 -*-
"""SA latency guard: health / coverage / action fast-lane latency checks."""
from __future__ import annotations

import json
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / 'dgtf_memory' / '.access_token').read_text(encoding='utf-8').strip()
BASE = 'https://127.0.0.1:8765'
CTX = ssl._create_unverified_context()
OUT = ROOT / 'docs' / 'reports' / 'sa_latency_latest.json'


def _get(path, timeout=30):
    t0 = time.time()
    sep = '&' if '?' in path else '?'
    with urllib.request.urlopen(BASE + path + sep + 't=' + TOKEN,
                                context=CTX, timeout=timeout) as r:
        d = json.loads(r.read().decode('utf-8', 'replace'))
    return d, int((time.time() - t0) * 1000)


def _post(path, body, timeout=60):
    t0 = time.time()
    sep = '&' if '?' in path else '?'
    req = urllib.request.Request(
        BASE + path + sep + 't=' + TOKEN,
        data=json.dumps(body, ensure_ascii=False).encode('utf-8'),
        headers={'Content-Type': 'application/json'}, method='POST')
    with urllib.request.urlopen(req, context=CTX, timeout=timeout) as r:
        d = json.loads(r.read().decode('utf-8', 'replace'))
    return d, int((time.time() - t0) * 1000)


def main() -> int:
    rows = []
    # warm caches + fast lane
    _get('/api/health?full=1')
    _get('/api/sa/links/coverage', 90)
    _post('/api/super_agent/unified/run', {
        'task': '延迟自检预热',
        'actions': [{'op': 'read_file', 'path': 'dgtf_memory/dsh_guard.json'}],
        'budget_mode': 'local_only', 'async': False, 'dispatch': True,
        'permission': 'read-only'}, 60)
    time.sleep(0.3)
    for i in range(5):
        h, hms = _get('/api/health?full=1')
        c, cms = _get('/api/sa/links/coverage', 30)
        a, ams = _post('/api/super_agent/unified/run', {
            'task': '延迟自检',
            'actions': [{'op': 'read_file', 'path': 'dgtf_memory/dsh_guard.json'}],
            'budget_mode': 'local_only', 'async': False, 'dispatch': True,
            'permission': 'read-only'}, 60)
        rows.append({'i': i, 'health_ms': hms, 'coverage_ms': cms,
                     'action_ms': ams, 'health_warnings': h.get('warnings'),
                     'coverage_active': (c.get('summary') or {}).get('backend_active'),
                     'action_ok': bool(a.get('ok'))})
    # 预热后测稳态：忽略首轮抖动
    steady = rows[1:] if len(rows) > 1 else rows
    hmax = max(x['health_ms'] for x in steady)
    cmax = max(x['coverage_ms'] for x in steady)
    amax = max(x['action_ms'] for x in steady)
    ok = (hmax <= 2000 and cmax <= 3000 and amax <= 3000
          and all(x['action_ok'] for x in steady)
          # ★ 2026-12-16：原判据写死 coverage_active == 12；后端数随配置合法变为 9 后
          #   即使延迟全部毫秒级也恒判红（实测 max 27/23/65ms，ok=false）。改为要求
          #   覆盖端点返回可用后端计数（>0；None 表示端点旧版无该字段，放行）。
          and all(x['coverage_active'] is None
                  or (isinstance(x['coverage_active'], int)
                      and x['coverage_active'] > 0)
                  for x in steady))
    out = {'ok': bool(ok), 'schema': 'meta_dgtf.sa.latency_guard.v1',
           'thresholds': {'health_ms': 2000, 'coverage_ms': 3000,
                          'action_ms': 3000},
           'max': {'health_ms': hmax, 'coverage_ms': cmax, 'action_ms': amax},
           'rows': rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False)[:2000])
    return 0 if ok else 2


if __name__ == '__main__':
    sys.exit(main())