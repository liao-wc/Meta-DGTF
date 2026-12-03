# -*- coding: utf-8 -*-
"""小SA single-module contract: self-model + mission + iteration + shim."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import xiaosa as xs  # noqa: E402
from dgtf_super_agent.src import self_kernel as sk  # noqa: E402


def test_xiaosa_is_single_module():
    assert xs.MODULE_ID == "xiaosa"
    for name in ("status", "mission_start", "mission_status",
                 "iteration_propose", "iteration_list", "xiaosa_status"):
        assert hasattr(xs, name), name
    assert "single module" in (sk.__doc__ or "")


def test_identity_and_self_state():
    st = xs.status()
    ident = (st.get("state") or {}).get("identity") or {}
    assert ident.get("name") == "小SA"
    assert ident.get("display_name") == "小SA"


def test_unified_status_contains_mission_and_iterations():
    out = xs.xiaosa_status()
    assert out["ok"] and out["module"] == "xiaosa"
    assert "identity" in out and "self" in out
    assert "mission" in out and isinstance(out["iterations"], list)


def test_compat_shim_is_same_implementation():
    assert sk.STATE_PATH == xs.STATE_PATH
    assert sk.status is xs.status
    assert sk.append_journal is xs.append_journal
