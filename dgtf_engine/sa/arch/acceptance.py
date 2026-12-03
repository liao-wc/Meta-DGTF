# -*- coding: utf-8 -*-
"""L9 发布后验收层：只读产物，做稳定性/可追溯检查。

不通过只标记，不改写答案；replay_key 不含墙钟，可跨次比较。
"""
from __future__ import annotations

import json
from pathlib import Path

from dgtf_engine.sa.arch import contracts


def _check(cid: str, ok: bool, detail: str = "", warn_only: bool = False) -> dict:
    return {"id": str(cid), "status": "pass" if ok else (
        "warn" if warn_only else "fail"), "detail": str(detail)[:500]}


def replay_key(arch: dict) -> str:
    a = dict(arch or {})
    decision = dict(a.get("decision") or {})
    engine = dict(a.get("engine") or {})
    layers = []
    for x in (a.get("layers") or []):
        if isinstance(x, dict):
            layers.append([str(x.get("layer") or ""), str(x.get("status") or "")])
    return contracts.digest({
        "task": str(a.get("task") or "")[:4000],
        "route": list(decision.get("route") or []),
        "engine": str(decision.get("engine") or ""),
        "backend": str(engine.get("backend") or ""),
        "answer": str(a.get("answer") or "")[:20000],
        "layers": layers,
    })


def accept(run_directory, arch: dict) -> dict:
    d = Path(run_directory or "")
    a = dict(arch or {})
    pub = dict(a.get("publication") or {})
    aud = dict(a.get("audit") or {})
    ext = dict(a.get("external") or {})
    key = replay_key(a)
    checks = [
        _check("acc.dir", d.is_dir(), str(d)),
        _check("acc.published", bool(pub.get("published")),
               "published=%s" % bool(pub.get("published"))),
        _check("acc.answer_md", (d / "answer.md").is_file(), "answer.md"),
        _check("acc.run_json", (d / "run.json").is_file(), "run.json"),
        _check("acc.audit_json", (d / "audit.json").is_file(), "audit.json"),
        _check("acc.audit_status", str(aud.get("status") or "") != "fail",
               str(aud.get("status") or "")),
        _check("acc.layers", len(a.get("layers") or []) == len(contracts.LAYER_IDS),
               "layers=%d" % len(a.get("layers") or [])),
        _check("acc.external_status",
               str(ext.get("status") or "") in contracts.EXTERNAL_STATUS,
               str(ext.get("status") or "")),
        _check("acc.replay_key", bool(key), key[:16]),
    ]
    statuses = [x["status"] for x in checks]
    if not pub.get("published"):
        status = "blocked"
    elif "fail" in statuses:
        status = "fail"
    elif "warn" in statuses or str(ext.get("status") or "") == "unverified":
        status = "warn"
    else:
        status = "pass"
    out = {"schema": contracts.ACCEPTANCE_SCHEMA, "status": status,
           "checks": checks, "replay_key": key, "run_dir": str(d)}
    try:
        d.mkdir(parents=True, exist_ok=True)
        (d / "acceptance.json").write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        out["error"] = str(exc)[:200]
    return out
