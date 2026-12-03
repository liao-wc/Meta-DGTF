# -*- coding: utf-8 -*-
"""All execution backends are owned by SA; dispatch attempts carry ownership."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import backend_dispatch as bd  # noqa: E402
from dgtf_engine.sa import backend_impls as bi  # noqa: E402


def test_registry_all_backends_owned_by_sa():
    out = bd.backend_ownership(bi.build_registry({}))
    assert out["ok"] and out["owner"] == "SA"
    assert out["policy"] == "all_execution_backends_owned_by_sa"
    assert out["count"] > 0
    for row in out["backends"]:
        assert row["owner"] == "SA", row
        assert row["managed_by"] == "sa", row
        assert row["identity"] == "SA/" + row["name"]


def test_plan_and_dispatch_carry_owner():
    class Fake(bd.BackendPort):
        name = "fake_sa_executor"
        kind = bd.KIND_CHAT

        def run(self, task, ctx, emit=None):
            return bd.BackendResult(True, answer="OK")

    reg = bd.BackendRegistry()
    reg.register(Fake())
    p = bd.plan("hi", {"backend": "fake_sa_executor"}, reg)
    assert p["ownership"]["fake_sa_executor"]["owner"] == "SA"
    out = bd.dispatch("hi", {"backend": "fake_sa_executor"}, reg)
    assert out["ok"] and out["owner"] == "SA"
    assert out["backend_identity"] == "SA/fake_sa_executor"
    assert out["attempts"][0]["owner"] == "SA"
    assert out["attempts"][0]["identity"] == "SA/fake_sa_executor"
