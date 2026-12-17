# -*- coding: utf-8 -*-
"""SA run trace 导出（本地 OpenTelemetry GenAI 语义约定对齐）。

前沿实践（2026）：Agent 可观测性的最小单位是**任务/轨迹**，不是单次请求；
trace 形状统一为 span 树（run → attempt → tool/event），属性名对齐
``gen_ai.*``，换后端（Langfuse/Phoenix/自托管）不用改埋点。

本模块只做确定性本地导出，不引入 OTel SDK 依赖：
- ``build_trace(run)``：把 SA run 转成 span 树（脱敏：不落 task/final 原文）；
- ``export_trace(run, root)``：幂等追加到 ``dgtf_memory/sa_traces/traces.jsonl``；
- ``read_traces(root, limit)``：供 App 面板/运行时检查读取最近轨迹与汇总。

所有失败都静默返回，不打断主链路（与 _sa_finalize_run 同纪律）。
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path

TRACE_REL = "dgtf_memory/sa_traces/traces.jsonl"
MAX_LINES = 2000
_LOCK = threading.Lock()
_CACHE = {"path": "", "seen": set(), "lines": 0}


def _sha(s) -> str:
    return hashlib.sha256(str(s or "").encode("utf-8", "replace")).hexdigest()


def _trace_id(run_id: str) -> str:
    return _sha("trace|" + str(run_id or ""))[:32]


def _span_id(rid: str, suffix: str) -> str:
    return _sha("span|%s|%s" % (rid, suffix))[:16]


def build_trace(run: dict) -> dict:
    """把一次 SA run 转成 trace（纯函数，不落盘、不含原文）。"""
    r = dict(run or {})
    rid = str(r.get("id") or "")
    task = str(r.get("task") or "")
    status = str(r.get("status") or "")
    created = float(r.get("created") or 0.0)
    finished = float(r.get("finished_at") or 0.0)
    attempts = r.get("attempts") or []
    backend = str(r.get("backend") or r.get("kind") or "")
    owner = str(r.get("owner") or "")
    duration_ms = 0.0
    if created and finished and finished >= created:
        duration_ms = round((finished - created) * 1000.0, 2)
    else:
        try:
            duration_ms = round(sum(float(a.get("ms") or 0)
                                    for a in attempts if isinstance(a, dict)), 2)
        except Exception:  # noqa: BLE001
            duration_ms = 0.0
    mandate = r.get("mandate") if isinstance(r.get("mandate"), dict) else {}
    trace_id = _trace_id(rid)
    run_span_id = _span_id(rid, "run")

    run_attrs = {
        "gen_ai.operation.name": "invoke_agent",
        "gen_ai.system": "meta_dgtf",
        "gen_ai.agent.name": owner or backend or "sa",
        "sa.run_id": rid,
        "sa.status": status,
        "sa.stop_reason": str(r.get("stop_reason") or "")[:80],
        "sa.backend": backend[:80],
        "sa.mode": str(r.get("mode") or "")[:40],
        "sa.attempt_count": len(attempts) if isinstance(attempts, list) else 0,
        "sa.task_sha256": _sha(task)[:16],
        "sa.task_chars": len(task),
        "sa.duration_ms": duration_ms,
        "sa.mandate_id": str(mandate.get("mandate_id") or ""),
        "sa.mandate_source": str(mandate.get("source") or ""),
    }
    spans = [{
        "span_id": run_span_id,
        "parent_id": "",
        "name": "agent.run",
        "kind": "internal",
        "start_ms": 0.0,
        "duration_ms": duration_ms,
        "attributes": run_attrs,
    }]

    offset = 0.0
    if isinstance(attempts, list):
        for i, a in enumerate(attempts[:20]):
            if not isinstance(a, dict):
                continue
            ms = float(a.get("ms") or 0)
            ab = str(a.get("backend") or backend or "")[:80]
            spans.append({
                "span_id": _span_id(rid, "attempt:%d" % i),
                "parent_id": run_span_id,
                "name": "agent.attempt",
                "kind": "client",
                "start_ms": round(offset, 2),
                "duration_ms": round(ms, 2),
                "attributes": {
                    "gen_ai.operation.name": "chat",
                    "gen_ai.system": ab or "meta_dgtf",
                    "gen_ai.request.model": ab,
                    "sa.attempt": i + 1,
                    "sa.ok": bool(a.get("ok")),
                    "sa.backend": ab,
                    "sa.note": str(a.get("note") or "")[:120],
                },
            })
            offset += max(0.0, ms)

    events = list(r.get("dispatch_events") or []) + list(r.get("timeline") or [])
    for i, ev in enumerate(events[:40]):
        if not isinstance(ev, dict):
            continue
        typ = str(ev.get("type") or ev.get("event") or "event")[:60]
        tool = str(ev.get("tool") or ev.get("name") or "")[:80]
        spans.append({
            "span_id": _span_id(rid, "event:%d" % i),
            "parent_id": run_span_id,
            "name": ("tool." + tool) if tool else ("event." + typ),
            "kind": "internal",
            "start_ms": None,
            "duration_ms": float(ev.get("ms") or ev.get("duration_ms") or 0.0),
            "attributes": {
                "sa.event.type": typ,
                "sa.tool.name": tool,
                "sa.event.ok": bool(ev.get("ok", True)),
                "sa.event.phase": str(ev.get("phase") or "")[:20],
            },
        })

    return {
        "schema": "dgtf.sa.trace.v1",
        "trace_id": trace_id,
        "run_id": rid,
        "ts": time.time(),
        "started_at": created,
        "finished_at": finished,
        "duration_ms": duration_ms,
        "status": status,
        "stop_reason": str(r.get("stop_reason") or "")[:80],
        "backend": backend[:80],
        "owner": owner[:80],
        "task_sha256": _sha(task)[:16],
        "task_chars": len(task),
        "mandate_id": str(mandate.get("mandate_id") or ""),
        "mandate_source": str(mandate.get("source") or ""),
        "spans": spans,
        "attributes": run_attrs,
    }


def _trace_path(root) -> Path:
    return Path(root or ".").resolve() / TRACE_REL


def export_trace(run: dict, root=".") -> dict:
    """幂等导出一条 trace；返回 {ok, written, run_id, trace_id}。"""
    try:
        r = run or {}
        rid = str(r.get("id") or "")
        if not rid or any(c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
                          for c in rid):
            return {"ok": False, "written": False, "error": "bad_run_id"}
        trace = build_trace(r)
        path = _trace_path(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        with _LOCK:
            raw = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
            lines = [ln for ln in raw.splitlines() if ln.strip()]
            if str(path) != _CACHE["path"]:
                _CACHE["path"] = str(path)
                _CACHE["seen"] = set()
                for ln in lines[-MAX_LINES:]:
                    try:
                        _CACHE["seen"].add(str(json.loads(ln).get("run_id") or ""))
                    except Exception:  # noqa: BLE001
                        pass
                _CACHE["lines"] = len(lines)
            if rid in _CACHE["seen"]:
                return {"ok": True, "written": False, "duplicate": True,
                        "run_id": rid, "trace_id": trace["trace_id"]}
            lines.append(json.dumps(trace, ensure_ascii=False))
            if len(lines) > MAX_LINES:
                lines = lines[-MAX_LINES:]
                tmp = path.with_suffix(".tmp")
                tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
                import os as _os
                _os.replace(str(tmp), str(path))
            else:
                with path.open("a", encoding="utf-8") as f:
                    f.write(lines[-1] + "\n")
            _CACHE["seen"].add(rid)
            _CACHE["lines"] = len(lines)
            return {"ok": True, "written": True, "run_id": rid,
                    "trace_id": trace["trace_id"]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "written": False,
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}


def read_traces(root=".", limit: int = 20) -> dict:
    """读取最近 trace 与汇总（任务级可观测性读数）。"""
    try:
        path = _trace_path(root)
        if not path.is_file():
            return {"ok": True, "traces": [], "total": 0, "summary": {}}
        lines = [ln for ln in path.read_text(encoding="utf-8", errors="replace").splitlines()
                 if ln.strip()]
        rows = []
        status_counts = {}
        dur = []
        span_total = 0
        for ln in lines:
            try:
                d = json.loads(ln)
            except Exception:  # noqa: BLE001
                continue
            st = str(d.get("status") or "unknown")
            status_counts[st] = status_counts.get(st, 0) + 1
            try:
                dur.append(float(d.get("duration_ms") or 0.0))
            except Exception:  # noqa: BLE001
                pass
            span_total += len(d.get("spans") or [])
            rows.append(d)
        total = len(rows)
        avg = round(sum(dur) / len(dur), 2) if dur else 0.0
        p95 = round(sorted(dur)[max(0, int(len(dur) * 0.95) - 1)], 2) if dur else 0.0
        recent = rows[-max(1, int(limit or 20)):]
        return {
            "ok": True,
            "traces": recent,
            "total": total,
            "span_total": span_total,
            "summary": {
                "total": total,
                "status_counts": status_counts,
                "avg_duration_ms": avg,
                "p95_duration_ms": p95,
                "error_rate": round(
                    (sum(v for k, v in status_counts.items()
                         if k not in ("done", "ok")) / total), 4)
                if total else 0.0,
            },
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:160]),
                "traces": [], "total": 0, "summary": {}}
