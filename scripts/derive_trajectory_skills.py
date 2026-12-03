# -*- coding: utf-8 -*-
"""Derive skill candidates from real self-iteration trajectories."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import skill_lifecycle as sl  # noqa: E402

TOKEN = (ROOT / 'dgtf_memory' / '.access_token').read_text(encoding='utf-8').strip()
BASE = 'https://127.0.0.1:8765'
CTX = ssl._create_unverified_context()
OUT = ROOT / 'docs' / 'reports' / 'trajectory_skills_latest.json'


def get(path, timeout=45):
    sep = '&' if '?' in path else '?'
    with urllib.request.urlopen(BASE + path + sep + 't=' + TOKEN,
                                context=CTX, timeout=timeout) as r:
        return json.loads(r.read().decode('utf-8', 'replace'))


def main() -> int:
    its = get('/api/self/iterations?limit=20').get('iterations') or []
    made = []
    for it in its:
        status = str(it.get('status') or '')
        if status not in ('merged', 'rolled_back'):
            continue
        changes = it.get('changes') or []
        files = [str((c or {}).get('file') or '') for c in changes]
        if not files or not all(f.startswith('docs/') for f in files):
            continue
        # 同类轨迹收敛为同一条通用技能，避免 hypothesis 不同导致候选污染。
        name = '受控自迭代：docs-only 受控 merge→rollback'
        res = sl.propose(
            name[:160],
            goal_pattern='受控自迭代：worktree → 检查 → 审批 → merge → 可 rollback',
            steps=['创建稀疏 worktree', '写入 docs-only 变更', '运行检查',
                   'commit + 审批', 'merge', '需要时 rollback 并验证文件删除'],
            tools=['self_iteration', 'git'],
            verifier='iteration status merged/rolled_back + revert evidence',
            provenance=['iteration:' + str(it.get('id')), 'status:' + status,
                        'merge_head:' + str(it.get('merge_head') or ''),
                        'files:' + ','.join(files)[:300]])
        made.append({'iteration': it.get('id'), 'status': status,
                     'ok': bool(res.get('ok')),
                     'deduplicated': bool(res.get('deduplicated')),
                     'skill': (res.get('skill') or {}).get('id'),
                     'skill_status': (res.get('skill') or {}).get('status')})
    out = {'schema': 'dgtf.trajectory_skills.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'iterations_considered': len(its), 'derived': made,
           'skills': sl.summary(300)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({'made': made, 'skills': {k: (out['skills'] or {}).get(k)
                    for k in ('total', 'active', 'candidate')}}, ensure_ascii=False, indent=1)[:3000])
    return 0


if __name__ == '__main__':
    sys.exit(main())