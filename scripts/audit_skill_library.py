# -*- coding: utf-8 -*-
"""Audit and compact duplicate skills by signature."""
from __future__ import annotations
import json, shutil, sys, time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import skill_lifecycle as sl  # noqa: E402

OUT = ROOT / 'docs' / 'reports' / 'skill_library_audit_latest.json'


def main() -> int:
    rows = sl._load()
    groups = {}
    for r in rows:
        groups.setdefault(str(r.get('signature') or ''), []).append(r)
    dups = {sig: g for sig, g in groups.items() if len(g) > 1}
    keep = []
    removed = []
    order = {'active': 0, 'candidate': 1, 'retired': 2}
    for r in rows:
        g = groups[str(r.get('signature') or '')]
        if len(g) == 1:
            keep.append(r)
            continue
        best = sorted(g, key=lambda x: (order.get(str(x.get('status')), 9),
                                        -int(x.get('success_count') or 0),
                                        -float(x.get('created') or 0)))[0]
        if r is best:
            keep.append(r)
        else:
            removed.append({'id': r.get('id'), 'status': r.get('status'),
                            'signature': r.get('signature')})
    backup = sl.SKILLS_PATH.with_suffix('.bak_' + time.strftime('%Y%m%d_%H%M%S'))
    if sl.SKILLS_PATH.is_file():
        shutil.copy2(sl.SKILLS_PATH, backup)
    sl._save(keep)
    counts = Counter(str(r.get('status')) for r in keep)
    rep = {'schema': 'dgtf.skill_library_audit.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'rows_before': len(rows), 'rows_after': len(keep),
           'removed': removed, 'duplicate_groups': len(dups),
           'status_counts': dict(counts), 'backup': str(backup)}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(rep, ensure_ascii=False, indent=1)[:4000])
    return 0


if __name__ == '__main__':
    sys.exit(main())
