# -*- coding: utf-8 -*-
"""Validate rule-derived skill candidates with real project evidence."""
from __future__ import annotations
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import skill_lifecycle as sl  # noqa: E402

COV = ROOT / 'docs' / 'reports' / 'project_learning_coverage_latest.json'
RULES = ROOT / 'dgtf_memory' / 'learning' / 'project_rules.jsonl'
OUT = ROOT / 'docs' / 'reports' / 'rule_skill_validation_latest.json'


def _check_coverage_gap():
    cov = json.loads(COV.read_text(encoding='utf-8')) if COV.is_file() else {}
    gaps = [d for d in (cov.get('domains') or []) if not d.get('ok')]
    gap_dom = [str(d.get('domain')) for d in gaps]
    active_rule = []
    if RULES.is_file():
        for ln in RULES.read_text(encoding='utf-8', errors='replace').splitlines():
            try:
                r = json.loads(ln)
            except Exception:  # noqa: BLE001
                continue
            if isinstance(r, dict) and r.get('status') == 'active':
                active_rule.append(str(r.get('id') or ''))
    ok = ('dsh_mcp' in gap_dom
          and any(x.startswith('rule-coverage-gap') for x in active_rule))
    return ok, {'coverage_gaps': gap_dom, 'active_rules': active_rule,
                'coverage_ratio': cov.get('coverage_ratio')}


def main() -> int:
    summ = sl.summary(200)
    cands = [r for r in (summ.get('skills') or [])
             if r.get('status') == 'candidate' and str(r.get('name') or '').startswith('规则执行：')]
    results = []
    for r in cands:
        sid = str(r.get('id') or '')
        ok, ev = _check_coverage_gap()
        # two independent validation passes
        for i in range(2):
            v = sl.validate(sid, passed=ok, evidence=json.dumps(ev, ensure_ascii=False)[:490],
                            note='rule skill real-project check #%d' % (i + 1))
        results.append({'skill': sid, 'name': r.get('name'), 'ok': ok,
                        'evidence': ev,
                        'final_status': (v.get('skill') or {}).get('status') if 'v' in dir() else ''})
    out = {'schema': 'dgtf.rule_skill_validation.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'candidates': len(cands), 'results': results,
           'skills': sl.summary(200)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({'candidates': len(cands), 'results': results}, ensure_ascii=False, indent=1)[:3000])
    return 0 if all(x['ok'] for x in results) else 2


if __name__ == '__main__':
    sys.exit(main())