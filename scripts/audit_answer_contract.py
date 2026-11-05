# -*- coding: utf-8 -*-
"""真实产物回答契约审计：检查回答是否包含路线要求的未知/张力/残余/证伪。"""
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT = Path('.').resolve()
sys.path.insert(0, str(ROOT / 'dgtf_engine'))
from dgtf_v2.visit_contract import route_answer_contract  # noqa: E402

# 字段 → 关键词组（命中任一即算覆盖）
GROUPS = {
    'descend': {
        '确定的部分': ['确定', '已知', '已证'],
        '被打破/失效的部分': ['打破', '失效', '不成立', '推翻'],
        '退回 0 的残余': ['未知', '留白', '未判定', '残余'],
        '证伪条件': ['证伪', '反例', '推翻'],
    },
    'ascend': {
        '构造出的结构': ['构造', '结构', '机制'],
        '证据/可检验动作': ['证据', '实验', '检验', '动作'],
        '仍然空白的部分': ['空白', '未知', '未测', '缺口'],
        '证伪条件': ['证伪', '反例', '推翻'],
    },
    'dialectic': {
        '整合后的回答': ['整合', '整体', '收束', '归纳'],
        '保留的张力/未判定': ['张力', '悬置', '未判定', '未知'],
        '残余风险': ['残余', '风险', '未交代'],
        '证伪条件': ['证伪', '反例', '推翻'],
    },
}

def audit(policy: str, text: str):
    groups = GROUPS.get(policy) or GROUPS['dialectic']
    present, missing = {}, []
    for name, kws in groups.items():
        hit = next((k for k in kws if k in text), '')
        present[name] = {'ok': bool(hit), 'hit': hit, 'keywords': kws}
        if not hit:
            missing.append(name)
    return {
        'schema': 'dgtf.answer_contract_audit.v1',
        'policy': policy,
        'groups': present,
        'coverage': round((len(groups) - len(missing)) / len(groups), 3),
        'missing': missing,
        'contract': route_answer_contract(policy, ''),
    }

def main():
    packs = sorted((ROOT / 'outputs').glob('*.packed.json'),
                   key=lambda p: p.stat().st_mtime, reverse=True)
    rows = []
    for p in packs:
        try:
            d = json.loads(p.read_text(encoding='utf-8'))
            ls = d.get('layer_scheduler') or {}
            goal = ls.get('goal') or {}
            if goal.get('reached_end') is not True:
                continue
            views = d.get('views') or {}
            if any('dry-layer' in str((v or {}).get('stop_reason') or '')
                   for v in views.values() if isinstance(v, dict)):
                continue
            md = p.with_name(p.name.replace('.packed.json', '.md'))
            if not md.is_file():
                continue
            text = md.read_text(encoding='utf-8', errors='replace')
            if '答案性内容' not in text or len(text) < 5000:
                continue
            policy = str(goal.get('policy') or 'dialectic')
            res = audit(policy, text)
            res.update({'source': p.name, 'md': md.name,
                        'answer_chars': len(text),
                        'goal': {'start': goal.get('start'), 'end': goal.get('end'),
                                 'reached_end': goal.get('reached_end')}})
            rows.append(res)
            if len(rows) >= 20:
                break
        except Exception:  # noqa: BLE001
            continue
    if not rows:
        raise SystemExit('no completed answer pack')
    n = len(rows)
    out = {
        'schema': 'dgtf.answer_contract_audit_batch.v1',
        'n_answers': n,
        'coverage_avg': round(sum(r['coverage'] for r in rows) / n, 3),
        'full_coverage': sum(1 for r in rows if not r['missing']),
        'missing_counts': {},
        'answers': rows,
        'note': 'real completed answers; no API; contract is not proof of truth',
    }
    for r in rows:
        for m in r.get('missing') or []:
            out['missing_counts'][m] = out['missing_counts'].get(m, 0) + 1
    (ROOT / 'docs/answer_contract_audit_latest.json').write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: out[k] for k in ('n_answers', 'coverage_avg',
                                          'full_coverage', 'missing_counts')},
                     ensure_ascii=False))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
