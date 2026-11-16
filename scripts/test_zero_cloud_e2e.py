# -*- coding: utf-8 -*-
"""零云端到端验收：三入口 dry 路由 → App 读数台 14 类，不调用任何 API。"""
from __future__ import annotations
import json, re, ssl, time, urllib.request
from pathlib import Path

ROOT = Path('.').resolve()
BASE = 'https://127.0.0.1:8765'

def _token():
    p = ROOT / 'dgtf_memory/.access_token'
    return p.read_text(encoding='utf-8').strip() if p.is_file() else ''

def _get(path):
    tok = _token()
    sep = '&' if '?' in path else '?'
    url = BASE + path + (sep + 't=' + tok if tok else '')
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
    with urllib.request.urlopen(url, timeout=60, context=ctx) as r:
        return json.loads(r.read().decode('utf-8', errors='replace'))

def main():
    t0 = time.time()
    matrix = json.loads((ROOT / 'docs/route_matrix_dry_latest.json').read_text(encoding='utf-8-sig'))
    assert matrix.get('ok') is True, matrix
    assert len(matrix.get('cases') or []) == 4, matrix

    ver = _get('/api/app/version')
    _current = tuple(int(x) for x in re.findall(r"\d+", str(ver.get('current'))) [:3])
    assert ver.get('ok') and _current >= (2, 4, 0), ver

    latest = _get('/api/readout/latest')
    assert latest.get('ok') is True, latest
    cats = (latest.get('readout') or {}).get('categories') or []
    assert len(latest['readout'].get('categories') or []) >= 14, len(cats)
    names = [c.get('id') for c in cats]
    assert 'ontology' in names, names

    dash = _get('/api/dashboard?fresh=1')
    lr = dash.get('live_readout') or {}
    assert lr.get('ok') is True, lr
    assert (lr.get('readout') or {}).get('n_categories') >= 14, lr

    out = {
        'schema': 'dgtf.zero_cloud_e2e.v1',
        'ts': time.strftime('%Y-%m-%d %H:%M:%S'),
        'ok': True,
        'wall_s': round(time.time() - t0, 2),
        'matrix_cases': [c.get('name') for c in matrix['cases']],
        'app_version': ver.get('current'),
        'live_name': latest.get('name'),
        'live_n_categories': len(cats),
        'live_category_names': names,
        'dashboard_live_ok': True,
        'api_calls_to_cloud': 0,
        'note': 'zero-cloud: dry route matrix plus local App readout; no DeepSeek call',
    }
    (ROOT / 'docs/zero_cloud_e2e_latest.json').write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False)[:1200])
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
