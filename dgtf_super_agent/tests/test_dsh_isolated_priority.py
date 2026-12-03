# -*- coding: utf-8 -*-
"""DSH policy: isolated execution + action tasks prioritize DSH."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import backend_impls as bi  # noqa: E402
from dgtf_engine.sa import backend_dispatch as bd  # noqa: E402
from dgtf_super_agent.src import dsh_client as dc  # noqa: E402


def _registry_with_dsh(monkeypatch):
    monkeypatch.setattr(bi.DSHBackend, "available",
                        lambda self, ctx: (True, ""))
    return bi.build_registry({})


def test_local_action_task_prefers_local_executor(monkeypatch):
    reg = _registry_with_dsh(monkeypatch)
    task = "请读取 dgtf_memory 目录并汇总文件数量"
    assert bd.needs_tools(task, {})
    for mode in ("local_first", "balanced", "frugal", "premium"):
        p = bd.plan(task, {"budget_mode": mode}, reg)
        assert p["chain"][0] != "dsh", (mode, p["chain"])
        assert any(x in p["chain"] for x in ("actions", "engine")), p["chain"]
        assert "本地动手任务：本地执行器优先，DSH 兜底" in p["reasons"]


def test_dsh_specific_task_prioritizes_dsh(monkeypatch):
    reg = _registry_with_dsh(monkeypatch)
    task = "请用 DSH 隔离会话分析当前项目并给出代码修复方案"
    for mode in ("local_first", "balanced", "frugal", "premium"):
        p = bd.plan(task, {"budget_mode": mode}, reg)
        assert p["chain"][0] == "dsh", (mode, p["chain"])
        assert "DSH 适配任务：隔离执行优先" in p["reasons"]


def test_chat_task_not_forced_dsh(monkeypatch):
    reg = _registry_with_dsh(monkeypatch)
    p = bd.plan("你好，介绍一下你自己", {"budget_mode": "balanced"}, reg)
    assert p["chain"][0] != "dsh"


def test_dsh_backend_uses_isolated_session(monkeypatch):
    calls = []

    def fake(task, timeout=240, poll=0.8, backend="super_agent",
             permission="read-only"):
        calls.append({"task": task, "backend": backend,
                      "permission": permission, "timeout": timeout})
        return {"ok": True, "answer": "ISO_OK", "session_id": "sess-iso",
                "workspace": "/tmp/iso"}

    monkeypatch.setattr(dc, "submit_isolated", fake)
    r = bi.DSHBackend().run("工具任务", {"permission": "workspace-write"})
    assert r.ok and r.answer == "ISO_OK"
    assert "dsh-isolated" in r.note
    assert calls and calls[0]["backend"] == "dsh"
    assert calls[0]["permission"] == "workspace-write"
