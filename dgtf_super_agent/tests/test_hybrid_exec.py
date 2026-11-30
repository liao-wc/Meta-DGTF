# -*- coding: utf-8 -*-
"""SA hybrid serial/parallel scheduler tests."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import hybrid_exec  # noqa: E402


def test_parallel_stage_preserves_order():
    tasks = [{'id': i, 'parallel': True} for i in range(4)]
    seen = []

    def fn(t):
        seen.append(t['id'])
        time.sleep(0.2)
        return {'ok': True, 'id': t['id']}

    t0 = time.time()
    rows = hybrid_exec.run_staged(tasks, fn, max_parallel=4)
    elapsed = time.time() - t0
    assert [r['id'] for r in rows] == [0, 1, 2, 3]
    assert elapsed < 0.55, elapsed


def test_mixed_stages_are_serial_barriers():
    tasks = [
        {'id': 1, 'parallel': True},
        {'id': 2, 'parallel': True},
        {'id': 3, 'parallel': False},
        {'id': 4, 'parallel': True},
    ]
    events = []

    def fn(t):
        events.append(('start', t['id']))
        time.sleep(0.05)
        events.append(('end', t['id']))
        return {'ok': True, 'id': t['id']}

    rows = hybrid_exec.run_staged(tasks, fn, max_parallel=4)
    assert [r['id'] for r in rows] == [1, 2, 3, 4]
    # write/serial barrier: id3 must start after both parallel reads end
    i3 = events.index(('start', 3))
    assert ('end', 1) in events[:i3]
    assert ('end', 2) in events[:i3]
    # id4 parallel stage starts after serial id3
    i4 = events.index(('start', 4))
    assert ('end', 3) in events[:i4]


def test_describe_stages():
    d = hybrid_exec.describe([
        {'parallel': True}, {'parallel': True}, {'parallel': False},
        {'parallel': True}])
    assert [s['mode'] for s in d['stages']] == [
        'parallel', 'serial', 'serial']
    assert d['tasks'] == 4