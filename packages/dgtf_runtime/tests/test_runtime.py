# -*- coding: utf-8 -*-
"""dgtf_runtime 的最小判据：只测契约、回滚、边界，不测 LLM、不联网。"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from dgtf_runtime import (DGTFRuntime, HookContext, RuntimeContractError,
                          validate_stage)

PKG = Path(__file__).resolve().parents[1]


def closure(**over):
    base = {
        "decision": "d",
        "actions": [{"owner": "o", "deadline": "2026-12-31",
                     "acceptance": "a", "rollback": "r"}],
        "not_do": ["x"],
        "residual_risks": ["y"],
        "provenance": ["p"],
        "confidence": 0.6,
    }
    base.update(over)
    return base


def hooks(record=None, *, bad_tension=False, bad_closure=False):
    def potential(ctx, **kw):
        if record is not None:
            record.append(("potential", ctx.stage, ctx.attempt))
        return {"aspects": ["成本", "质量"]}

    def converge(ctx, **kw):
        if record is not None:
            record.append(("converge", ctx.stage, ctx.attempt))
        if ctx.stage == "1":
            return {"answers": [{"label": "decidable", "text": "t",
                                 "citations": ["c"]}], "coverage": 1.0}
        return closure(decision="ok")

    def tension(ctx, **kw):
        if record is not None:
            record.append(("tension", ctx.stage, ctx.attempt))
        if bad_tension and ctx.attempt == 1:
            raise RuntimeError("boom")
        return {"claims": ["c"], "defeated": [], "undecided": [],
                "score": 0.5}

    return {"potential": potential, "converge": converge, "tension": tension}


def test_happy_path_runs_four_stages():
    rec = []
    rt = DGTFRuntime(hooks(rec))
    r = rt.run("q", {"route": ["0", "1", "both", "all"]})
    assert r.ok is True
    assert r.route == ["0", "1", "both", "all"]
    assert sorted(r.artifacts) == ["0", "1", "all", "both"]
    assert r.closure["decision"] == "ok"
    assert r.usage["calls"] == 4
    assert [t["action"] for t in r.trace] == ["done"] * 4
    assert len(r.checkpoints) == 4
    assert r.to_dict()["schema"] == "dgtf.runtime.v1"


def test_empty_aspects_rejected():
    h = hooks()
    h["potential"] = lambda ctx, **kw: {"aspects": []}
    r = DGTFRuntime(h).run("q")
    assert r.ok is False
    assert "aspects" in r.errors[0]
    assert r.artifacts == {}


def test_decidable_requires_citations():
    h = hooks()
    h["converge"] = lambda ctx, **kw: {
        "answers": [{"label": "decidable", "text": "t"}], "coverage": 1.0}
    r = DGTFRuntime(h).run("q", {"route": ["1"]})
    assert r.ok is False
    assert "citations" in r.errors[0]


def test_empty_answers_allowed_for_abstain():
    """三态允许全弃权：空 answer_set 合法（与 contracts.py 同口径）。"""
    h = hooks()
    h["converge"] = lambda ctx, **kw: {"answers": [], "coverage": 0.0}
    r = DGTFRuntime(h).run("q", {"route": ["1"]})
    assert r.ok is True
    assert r.artifacts["1"]["answers"] == []


def test_closure_requires_not_do():
    h = hooks()
    h["converge"] = lambda ctx, **kw: closure(not_do=[])
    r = DGTFRuntime(h).run("q", {"route": ["all"]})
    assert r.ok is False
    assert "not_do" in r.errors[0]


def test_both_score_range():
    h = hooks()
    h["tension"] = lambda ctx, **kw: {"claims": [], "defeated": [],
                                      "undecided": [], "score": 1.5}
    r = DGTFRuntime(h).run("q", {"route": ["both"]})
    assert r.ok is False
    assert "score" in r.errors[0]


def test_rollback_then_retry_is_idempotent():
    rec = []
    rt = DGTFRuntime(hooks(rec, bad_tension=True), retry_max=1)
    r = rt.run("q", {"route": ["0", "1", "both", "all"]})
    assert r.ok is True
    actions = [(t["stage"], t["action"]) for t in r.trace]
    assert ("both", "rollback") in actions
    assert ("both", "retry") in actions
    assert ("both", "done") in actions
    # 回滚只回退到本步之前：0/1 的产物保留，且 both 只有一份
    assert sorted(r.artifacts) == ["0", "1", "all", "both"]
    assert r.artifacts["both"]["score"] == 0.5
    # 张力钩子被调用 2 次（失败 1 + 成功 1），其余各 1 次
    assert len([x for x in rec if x[0] == "tension"]) == 2


def test_rollback_exhausted_returns_no_partial_closure():
    rt = DGTFRuntime(hooks(bad_tension=True), retry_max=0)
    r = rt.run("q", {"route": ["0", "1", "both", "all"]})
    assert r.ok is False
    assert r.closure == {}
    assert "both" not in r.artifacts
    assert r.errors and "boom" in r.errors[0]


def test_route_subset_has_no_closure():
    r = DGTFRuntime(hooks()).run("q", {"route": ["0", "1"]})
    assert r.ok is True
    assert r.closure == {}
    assert "all" not in r.artifacts


def test_budget_exhausted_is_explicit():
    r = DGTFRuntime(hooks()).run("q", {"max_calls": 2})
    assert r.ok is False
    assert any("budget_exhausted" in e for e in r.errors)


def test_runtime_imports_only_stdlib():
    """依赖边界判据：runtime/hooks 不得导入 App/引擎/本地模型/网络 SDK。"""
    forbidden = ("dgtf_app", "dgtf_engine", "dgtf_super_agent",
                 "dgtf_local_llm", "local_model", "openai", "requests",
                 "httpx", "yaml", "jieba")
    for name in ("runtime.py", "hooks.py", "__init__.py"):
        tree = ast.parse((PKG / name).read_text(encoding="utf-8"))
        mods = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                mods += [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                mods.append(node.module)
        for mod in mods:
            assert not mod.startswith(forbidden), "%s imports %s" % (name, mod)


def test_validate_stage_is_public_and_strict():
    with pytest.raises(RuntimeContractError):
        validate_stage("1", {"answers": "not-a-list", "coverage": 0.0})
    validate_stage("1", {"answers": [], "coverage": 0.0})
    validate_stage("0", {"aspects": ["a"]})


def test_adapter_redacts_key():
    from dgtf_runtime.adapters import make_llm, redact
    assert redact("HTTP 401 for sk-secret", "sk-secret") == "HTTP 401 for ***"
    assert callable(make_llm("m", api_key="sk-x"))
