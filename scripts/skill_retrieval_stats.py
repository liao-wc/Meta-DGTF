# -*- coding: utf-8 -*-
"""Report skill retrieval hit-rate from real governor prompt builds."""
from __future__ import annotations
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import skill_lifecycle as sl  # noqa: E402

OUT = ROOT / 'docs' / 'reports' / 'skill_retrieval_stats_latest.json'


def main() -> int:
    s = sl.retrieval_stats(2000)
    rep = {'schema': 'dgtf.skill_retrieval_stats.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'total': s.get('total'), 'hits': s.get('hits'),
           'hit_ratio': s.get('hit_ratio'),
           'relevant_hits': s.get('relevant_hits'),
           'relevant_ratio': s.get('relevant_ratio'),
           'recent': s.get('recent') or []}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({k: rep[k] for k in ('total', 'hits', 'hit_ratio',
                                          'relevant_hits', 'relevant_ratio')},
                     ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
