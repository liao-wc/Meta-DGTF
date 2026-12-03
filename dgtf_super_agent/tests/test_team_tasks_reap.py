# -*- coding: utf-8 -*-
import json
import sys
import time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import team_tasks as tt  # noqa: E402


def test_reap_stale_pending_and_claimed(tmp_path):
    t1 = tt.create(tmp_path, 'old pending', owner='sa')
    t2 = tt.create(tmp_path, 'old claimed', owner='sa')
    tt.claim(tmp_path, t2['id'], 'sa')
    obj = json.loads((tmp_path / tt.REL).read_text(encoding='utf-8'))
    for row in obj['tasks']:
        row['updated'] = time.time() - 7200
    (tmp_path / tt.REL).write_text(json.dumps(obj), encoding='utf-8')
    out = tt.reap_stale(tmp_path, max_age_s=1800)
    assert out['ok'] is True
    assert out['reaped'] == 2
    rows = tt.ls(tmp_path).get('tasks') or []
    assert all(r.get('status') == 'blocked' for r in rows)
    assert all('stale_reaped' in str(r.get('error')) for r in rows)


def test_reap_keeps_recent(tmp_path):
    tt.create(tmp_path, 'new', owner='sa')
    out = tt.reap_stale(tmp_path, max_age_s=1800)
    assert out['reaped'] == 0
