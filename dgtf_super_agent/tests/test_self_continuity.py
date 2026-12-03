# -*- coding: utf-8 -*-
"""Self continuity/task stats/limits are grounded in local files."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import self_kernel as sk  # noqa: E402


def test_continuity_shape():
    c = sk.continuity_snapshot()
    for key in ("journal_path", "last_journal_seq", "daemon_age_s",
                "guard_age_s", "last_mission"):
        assert key in c
    assert c["journal_path"].endswith("journal.jsonl")


def test_task_stats_and_limits():
    s = sk.task_stats(200)
    assert "autonomy_missions" in s and "by_status" in s
    lm = sk.limits_snapshot()
    assert "functional_self_model_only" in lm
    assert "browser_automation" in lm
    assert "complex_planning" in lm
