# -*- coding: utf-8 -*-
"""Shared harness for the frozen pure-chat golden corpus (M0)."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from dgtf_engine.sa import backend_dispatch as bd
from dgtf_engine.sa import arch as dgtf_arch

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "chat_golden.json"


def load_cases() -> list:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return list(data.get("cases") or [])


class GoldenBackend(bd.BackendPort):
    """Deterministic pure-chat backend; never executes tools."""

    name = "remote"
    kind = bd.KIND_CHAT
    cost = bd.COST_FREE
    quality = 5

    def __init__(self, answer: str):
        self._answer = str(answer)

    def available(self, ctx):
        return True, ""

    def run(self, task, ctx, emit=None):
        return bd.BackendResult(True, answer=self._answer, note="golden")


def run_case(case: dict, root=None):
    reg = bd.BackendRegistry()
    reg.register(GoldenBackend(case.get("answer") or ""))
    text = str(case.get("task") or "")
    ctx = {"run_id": "sa-golden-" + str(case.get("id") or "x"),
           "session_id": "golden",
           "history": list(case.get("history") or [])}
    base = Path(root) if root else Path(tempfile.mkdtemp(prefix="sa_golden_"))
    return dgtf_arch.run(text, ctx=ctx, registry=reg, root=base)


def check_case(case: dict, out: dict) -> list:
    """Return a list of human-readable failures (empty = pass)."""
    bad = []
    cid = str(case.get("id") or "?")
    if out.get("answer") != case.get("answer"):
        bad.append("%s final != golden: %r != %r"
                   % (cid, out.get("answer"), case.get("answer")))
    if out.get("backend") != "remote":
        bad.append("%s backend=%r" % (cid, out.get("backend")))
    if out.get("stop_reason") != "ok":
        bad.append("%s stop_reason=%r" % (cid, out.get("stop_reason")))
    if not out.get("ok"):
        bad.append("%s ok=False" % cid)
    arch = out.get("arch") or {}
    if len(arch.get("layers") or []) != 11:
        bad.append("%s layers=%d" % (cid, len(arch.get("layers") or [])))
    if arch.get("legacy"):
        bad.append("%s legacy=True" % cid)
    if (arch.get("audit") or {}).get("status") == "fail":
        bad.append("%s audit=fail" % cid)
    if not (arch.get("publication") or {}).get("published"):
        bad.append("%s not published" % cid)
    if (arch.get("output") or {}).get("mode") != "hybrid":
        bad.append("%s output.mode=%r" % (cid, (arch.get("output") or {}).get("mode")))
    return bad
