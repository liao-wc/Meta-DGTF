# -*- coding: utf-8 -*-
"""Derive skill candidates from active project rules."""
from __future__ import annotations
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import skill_lifecycle as sl  # noqa: E402

RULES = ROOT / 'dgtf_memory' / 'learning' / 'project_rules.jsonl'
OUT = ROOT / 'docs' / 'reports' / 'rule_skills_latest.json'

MAP = {
    'rule-coverage-gap': {
        'name': '规则执行：覆盖缺口保持直证门',
        'tools': ['coverage', 'autonomy_status'],
        'steps': ['读取 /api/sa/links/coverage', '定位 backend_unavailable 或 direct-proof 缺口',
                  '把缺口标记为直证门/外部门', '不在常规链路重复重试，等待直接证据'],
    },
    'rule-feedback-stall': {
        'name': '规则执行：反馈停滞自动补跑',
        'tools': ['self_feedback', 'self_cycle', 'learning_snapshot'],
        'steps': ['读取 learning snapshot delta', '确认 feedback/journal 连续零增量',
                  '执行 self_feedback tick', '执行 self_cycle light', '再写 snapshot 验证增量'],
    },
    'rule-pending-rise': {
        'name': '规则执行：提案增长先策略匹配',
        'tools': ['autonomy_policy', 'knowledge_housekeeping'],
        'steps': ['读取 pending 提案', '匹配策略账本', '命中则自动处理', '未命中才升级人工'],
    },
}


def main() -> int:
    rules = []
    if RULES.is_file():
        for ln in RULES.read_text(encoding='utf-8', errors='replace').splitlines():
            try:
                r = json.loads(ln)
            except Exception:  # noqa: BLE001
                continue
            if isinstance(r, dict) and r.get('status') == 'active':
                rules.append(r)
    made = []
    for r in rules:
        rid = str(r.get('id') or '')
        spec = None
        for prefix, s in MAP.items():
            if rid.startswith(prefix):
                spec = s
                break
        if not spec:
            continue
        res = sl.propose(
            spec['name'], goal_pattern=str(r.get('rule') or '')[:300],
            steps=spec['steps'], tools=spec['tools'],
            verifier='rule consumer + learning snapshot evidence',
            provenance=['rule:' + rid, str(r.get('rule') or '')[:300],
                        'at:' + str(r.get('at') or '')])
        made.append({'rule': rid, 'ok': bool(res.get('ok')),
                     'deduplicated': bool(res.get('deduplicated')),
                     'skill': (res.get('skill') or {}).get('id'),
                     'status': (res.get('skill') or {}).get('status')})
    out = {'schema': 'dgtf.rule_skills.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'active_rules': len(rules), 'derived': made,
           'skills': sl.summary(200)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == '__main__':
    sys.exit(main())