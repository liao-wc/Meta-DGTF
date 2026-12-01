# -*- coding: utf-8 -*-
"""Derive deterministic project rules from learning snapshots (deduped JSONL)."""
from __future__ import annotations
import hashlib, json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HIST = ROOT / 'dgtf_memory' / 'learning' / 'project_learning_history.jsonl'
RULES = ROOT / 'dgtf_memory' / 'learning' / 'project_rules.jsonl'
OUT = ROOT / 'docs' / 'reports' / 'project_rules_latest.json'


def _rows(limit=50):
    if not HIST.is_file():
        return []
    out = []
    for ln in HIST.read_text(encoding='utf-8', errors='replace').splitlines():
        try:
            r = json.loads(ln)
        except Exception:  # noqa: BLE001
            continue
        if isinstance(r, dict):
            out.append(r)
    return out[-limit:]


def _rule(rid, text, evidence, domain='project', severity='info'):
    return {'id': rid, 'rule': text, 'domain': domain,
            'severity': severity, 'evidence': evidence,
            'status': 'active', 'at': time.strftime('%Y-%m-%dT%H:%M:%S')}


def derive(rows):
    rules = []
    if not rows:
        return rules
    # 1) persistent coverage gaps
    tail = rows[-8:]
    gaps = {}
    for r in tail:
        for g in r.get('coverage_gaps') or []:
            gaps[g] = gaps.get(g, 0) + 1
    for g, n in gaps.items():
        if n >= 3:
            rid = 'rule-coverage-gap-' + hashlib.sha1(g.encode()).hexdigest()[:8]
            rules.append(_rule(
                rid, '覆盖缺口 %s 连续出现≥3次：标记为待直接验证门，不在常规链路重复重试。' % g,
                {'gap': g, 'occurrences': n, 'window': len(tail)},
                domain='coverage', severity='warn'))
    # 2) feedback/journal stall
    zero = 0
    for r in rows[-4:]:
        d = r.get('delta') or {}
        if d.get('feedback_runs') == 0 and d.get('journal_seq') == 0:
            zero += 1
    if zero >= 3:
        rules.append(_rule(
            'rule-feedback-stall-3',
            '反馈与 journal 连续≥3个快照无增量：触发 self_feedback + self_cycle，而不是继续空等。',
            {'consecutive_zero_deltas': zero}, domain='feedback',
            severity='warn'))
    # 3) pending queue policy
    bad = [r for r in rows[-5:] if (r.get('pending') or 0) > 0]
    if len(bad) >= 2:
        rules.append(_rule(
            'rule-pending-rise',
            'pending 连续≥2快照非零：先走策略账本匹配，匹配不到再升级人工。',
            {'pending_snapshots': len(bad)}, domain='proposal',
            severity='warn'))
    # 4) stable state
    stable = [r for r in rows[-3:]
              if r.get('coverage_ratio') == 1.0 and (r.get('pending') or 0) == 0]
    if len(stable) >= 3:
        rules.append(_rule(
            'rule-steady-state',
            '覆盖率=1 且 pending=0 连续≥3快照：维持周期巡检，不新增人工门。',
            {'snapshots': len(stable)}, domain='stability', severity='info'))
    return rules


def main() -> int:
    rows = _rows()
    rules = derive(rows)
    old = {}
    if RULES.is_file():
        for ln in RULES.read_text(encoding='utf-8', errors='replace').splitlines():
            try:
                r = json.loads(ln)
            except Exception:  # noqa: BLE001
                continue
            if isinstance(r, dict) and r.get('id'):
                old[r['id']] = r
    added = []
    for r in rules:
        if r['id'] in old:
            continue
        old[r['id']] = r
        added.append(r)
        RULES.parent.mkdir(parents=True, exist_ok=True)
        with RULES.open('a', encoding='utf-8') as f:
            f.write(json.dumps(r, ensure_ascii=False) + chr(10))
    out = {'schema': 'dgtf.project_rules.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'snapshots': len(rows), 'added': added,
           'rules': list(old.values())}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == '__main__':
    sys.exit(main())