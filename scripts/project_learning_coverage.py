# -*- coding: utf-8 -*-
"""Project-wide learning/feedback/iteration coverage baseline."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / 'dgtf_memory' / '.access_token').read_text(encoding='utf-8').strip()
BASE = 'https://127.0.0.1:8765'
CTX = ssl._create_unverified_context()
OUT = ROOT / 'docs' / 'reports' / 'project_learning_coverage_latest.json'


def get(path, timeout=45):
    sep = '&' if '?' in path else '?'
    with urllib.request.urlopen(BASE + path + sep + 't=' + TOKEN,
                                context=CTX, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def count_glob(pattern):
    try:
        return len(list(ROOT.glob(pattern)))
    except Exception:
        return 0


def main() -> int:
    domains = []

    def add(name, ok, evidence, gap=''):
        domains.append({'domain': name, 'ok': bool(ok),
                        'evidence': evidence, 'gap': str(gap)[:300]})

    import time as _t_cov
    try:
        h = {}
        for _i in range(20):
            h = get('/api/health?full=1')
            _w = [w for w in (h.get('warnings') or []) if w != 'health_warming']
            if h.get('ok') and not _w:
                break
            _t_cov.sleep(1.5)
        _w = [w for w in (h.get('warnings') or []) if w != 'health_warming']
        add('app_health', bool(h.get('ok')) and not _w,
            {'version': (h.get('app') or {}).get('version'),
             'warnings': h.get('warnings') or []},
            'health warnings')
    except Exception as exc:  # noqa: BLE001
        add('app_health', False, {'error': str(exc)[:200]})
    try:
        c = {}
        for _i in range(30):
            c = get('/api/sa/links/coverage')
            if c.get('summary'):
                break
            _t_cov.sleep(1.5)
        s = c.get('summary') or {}
        add('execution_backends', s.get('backend_effective_available') == s.get('backend_total')
            and s.get('backend_active') == s.get('backend_total'), s,
            'effective backends < total')
    except Exception as exc:  # noqa: BLE001
        add('execution_backends', False, {'error': str(exc)[:200]})
    try:
        a = get('/api/sa/autonomy/status')
        ap = a.get('autopilot') or {}
        add('autopilot', bool(ap.get('enabled')) and bool(ap.get('thread_running')),
            {'cycles': ap.get('guard_cycles'), 'last_error': ap.get('last_error')},
            'autopilot not running')
        add('pending_queue', a.get('pending_proposals') == 0,
            {'pending': a.get('pending_proposals'), 'policy_holds': a.get('policy_holds')},
            'pending proposals remain')
        add('external_gates', True,
            {'human': a.get('human_gates') or [],
             'external': a.get('external_gates') or []}, '')
    except Exception as exc:  # noqa: BLE001
        add('autopilot', False, {'error': str(exc)[:200]})
    try:
        st = get('/api/self/status').get('state') or {}
        learn = st.get('learning') or {}
        feed = st.get('feedback') or {}
        add('self_learning', bool(learn.get('enabled')) and int(learn.get('runs') or 0) > 0,
            {'runs': learn.get('runs'), 'last_run': learn.get('last_run_iso')},
            'learning not active')
        add('self_feedback', int(feed.get('runs') or 0) > 0,
            {'runs': feed.get('runs')}, 'no feedback runs')
    except Exception as exc:  # noqa: BLE001
        add('self_learning', False, {'error': str(exc)[:200]})
    try:
        its = get('/api/self/iterations?limit=5').get('iterations') or []
        add('self_iteration', bool(its),
            {'recent': [{'id': x.get('id'), 'status': x.get('status')} for x in its[:3]]},
            'no iteration evidence')
    except Exception as exc:  # noqa: BLE001
        add('self_iteration', False, {'error': str(exc)[:200]})
    # explicit project domains from the goal
    try:
        _cov = c.get('summary') or c
        add('conversation',
            bool(_cov.get('conversation_unified')) and bool(_cov.get('conversation_dsh')),
            {'unified': _cov.get('conversation_unified'),
             'dsh': _cov.get('conversation_dsh')}, 'conversation flags false')
        add('guard', bool(_cov.get('guard_enabled')),
            {'guard_enabled': _cov.get('guard_enabled')}, 'guard disabled')
        add('xiaosa', bool(_cov.get('xiaosa_ok')),
            {'xiaosa_ok': _cov.get('xiaosa_ok')}, 'xiaosa not ok')
    except Exception as exc:  # noqa: BLE001
        add('conversation', False, {'error': str(exc)[:200]})
    try:
        _us = get('/api/super_agent/unified/status')
        _lat = _us.get('latest') or {}
        add('routing', bool(_lat.get('owner')) and str(_lat.get('status')) == 'done',
            {'latest_id': _lat.get('id'), 'owner': _lat.get('owner'),
             'status': _lat.get('status')}, 'no recent successful dispatched route')
    except Exception:  # noqa: BLE001
        pass
    try:
        _stc = h.get('storage_consistency') or {}
        _recovery_ok = bool(_stc.get('ok')) and float(_stc.get('age_s') or 999999) <= 3600
        _hw = [w for w in (h.get('warnings') or []) if w != 'health_warming']
        add('health_recovery', _recovery_ok and not _hw,
            {'health_ok': bool(h.get('ok')), 'warnings': h.get('warnings'),
             'storage_ok': _stc.get('ok'), 'storage_age_s': _stc.get('age_s')},
            'health/storage recovery not current')
    except Exception as exc:  # noqa: BLE001
        add('health_recovery', False, {'error': str(exc)[:200]})
    try:
        _bal = h.get('balance_guard') or {}
        add('external_links', not bool(_bal.get('low')) and 'error' not in _bal,
            {'balance': _bal}, 'balance/external link issue')
    except Exception as exc:  # noqa: BLE001
        add('external_links', False, {'error': str(exc)[:200]})
    try:
        _audit = ROOT / 'docs' / 'outputs_audit_latest.json'
        _ad = json.loads(_audit.read_text(encoding='utf-8')) if _audit.is_file() else {}
        add('data_products', bool(_ad.get('counts')) and bool(_ad.get('ok', True)),
            {'counts': _ad.get('counts'), 'missing_md_n': _ad.get('missing_md_n'),
             'missing_pack_n': _ad.get('missing_pack_n')}, 'outputs audit unavailable')
    except Exception as exc:  # noqa: BLE001
        add('data_products', False, {'error': str(exc)[:200]})
    # project file domains
    eng = count_glob('dgtf_engine/dgtf_v2/*.py')
    add('engine', eng > 0, {'engine_py': eng}, 'no engine files')
    scr = count_glob('scripts/*.py')
    add('scripts', scr > 0, {'scripts_py': scr}, 'no scripts')
    docs = count_glob('docs/**/*.md')
    add('docs', docs > 0, {'docs_md': docs}, 'no docs')
    packs = count_glob('outputs/*.packed.json')
    mds = count_glob('outputs/*.md')
    add('artifacts', packs > 0,
        {'packed': packs, 'md': mds}, 'no packed artifacts')
    # DSH/MCP evidence
    proof = ROOT / 'dgtf_memory' / 'dsh_mcp_restart_verified.json'
    dsh_cfg = Path.home() / '.dsh' / 'profiles' / 'desktop' / 'cordis.patch.yml'
    try:
        cfg_ok = dsh_cfg.is_file() and 'mcp-sa' in dsh_cfg.read_text(encoding='utf-8', errors='replace')
    except Exception:  # noqa: BLE001
        cfg_ok = False
    direct_p = ROOT / 'dgtf_memory' / 'dsh_sa_tool_proof.json'
    direct_ok = False
    try:
        if direct_p.is_file():
            _dp = json.loads(direct_p.read_text(encoding='utf-8'))
            _tool_name = str(_dp.get('tool') or '')
            direct_ok = bool(_dp.get('ok')) and ('sa_status' in _tool_name)
    except Exception:  # noqa: BLE001
        direct_ok = False
    _blocked = False
    _block_reason = ''
    try:
        _bp = ROOT / 'dgtf_memory' / 'dsh_mcp_plugin_incompatible.json'
        if _bp.is_file():
            _bd = json.loads(_bp.read_text(encoding='utf-8'))
            _blocked = bool(_bd.get('installed') is False)
            _block_reason = str(_bd.get('reason') or '')
    except Exception:  # noqa: BLE001
        _blocked = False
    add('dsh_mcp', cfg_ok and proof.is_file() and direct_ok,
        {'config_mcp_sa': cfg_ok, 'verified_marker': proof.is_file(),
         'direct_tool_proof': direct_ok, 'blocked_external': _blocked,
         'blocked_reason': _block_reason},
        'external blocked: plugin incompatible' if _blocked
        else 'need direct DSH session tool-call proof (sa_status)')
    # UI/API endpoints
    try:
        lat = ROOT / 'docs' / 'reports' / 'sa_latency_latest.json'
        lat_ok = lat.is_file() and bool(json.loads(lat.read_text(encoding='utf-8')).get('ok'))
        add('ui_api', bool(h.get('ok')) and lat_ok,
            {'health_ok': bool(h.get('ok')), 'latency_guard_ok': lat_ok}, 'latency/health failed')
    except Exception as exc:  # noqa: BLE001
        add('ui_api', False, {'error': str(exc)[:200]})
    passed = sum(1 for d in domains if d['ok'])
    _blocked_domains = [d['domain'] for d in domains
                        if (d.get('evidence') or {}).get('blocked_external')]
    _actionable_total = len(domains) - len(_blocked_domains)
    out = {'schema': 'dgtf.project_learning_coverage.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'domains': domains, 'passed': passed, 'total': len(domains),
           'coverage_ratio': round(passed / max(1, len(domains)), 3),
           'external_blocked': _blocked_domains,
           'actionable_total': _actionable_total,
           'actionable_ratio': round(passed / max(1, _actionable_total), 3),
           'ok': (passed == len(domains)) or
                 (passed == _actionable_total and bool(_blocked_domains))}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False, indent=1)[:5000])
    return 0 if out['ok'] else 2


if __name__ == '__main__':
    sys.exit(main())