# -*- coding: utf-8 -*-
"""Planned-actions pipeline: planner -> parse -> whitelist -> execute."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa.backend_dispatch import BackendResult  # noqa: E402
from dgtf_super_agent.src.planned_actions_backend import (  # noqa: E402
    PlannedActionsBackend, parse_actions)


class FakePlanner:
    def __init__(self, text):
        self.text = text

    def run(self, task, ctx=None, emit=None):
        return BackendResult(True, answer=self.text, progress=True,
                             note='fake planner')


def test_plan_parse_execute_roundtrip(tmp_path):
    (tmp_path / 'tmp').mkdir()
    planner = FakePlanner('[{"op":"mkdir","path":"tmp/plan_round6"}]')
    b = PlannedActionsBackend(planner=planner)
    ctx = {'root': str(tmp_path), 'allow_planning': True,
           'permission': 'workspace-write'}
    assert b.available(ctx)[0] is True
    out = b.run('创建目录 tmp/plan_round6', ctx)
    assert out.ok, out.note
    assert (tmp_path / 'tmp' / 'plan_round6').is_dir()
    assert out.meta.get('planned_actions')


def test_plan_rejects_unsafe_path(tmp_path):
    (tmp_path / 'tmp').mkdir()
    planner = FakePlanner('[{"op":"write_file","path":"docs/x.md","content":"x"}]')
    b = PlannedActionsBackend(planner=planner)
    ctx = {'root': str(tmp_path), 'allow_planning': True,
           'permission': 'workspace-write'}
    out = b.run('写 docs/x.md', ctx)
    assert out.ok is False
    assert '白名单' in out.note or '拒绝' in out.note


def test_parse_actions_tolerates_fence():
    assert parse_actions('```json\n[{"op":"mkdir","path":"tmp/a"}]\n```')
    assert parse_actions('not json') == []