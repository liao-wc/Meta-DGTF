# -*- coding: utf-8 -*-
"""Runtime statistics for dynamic orchestration choices (online optimization)."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path


def _path(root) -> Path:
    return Path(root).resolve() / "dgtf_memory" / "autonomy" / "orchestration_stats.json"


def _load(root) -> dict:
    try:
        return json.loads(_path(root).read_text(encoding="utf-8"))
    except Exception:
        return {"schema": "meta_dgtf.orchestration.stats.v1", "modes": {}}


def _save(root, data: dict) -> None:
    p = _path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        os.replace(str(tmp), str(p))
    except Exception:
        pass


def key(plan: dict) -> str:
    layers = ",".join(plan.get("layers") or [])
    return "%s|%s" % (plan.get("mode") or "native", layers)


def record(root, plan: dict, elapsed_ms: float, ok: bool,
           tokens: int = 0) -> dict:
    data = _load(root)
    k = key(plan or {})
    row = data.setdefault("modes", {}).setdefault(k, {
        "mode": (plan or {}).get("mode") or "native",
        "layers": (plan or {}).get("layers") or [],
        "task_class": (plan or {}).get("task_class") or "",
        "n": 0, "ok": 0, "fail": 0, "avg_ms": 0.0, "tokens": 0,
        "last_at": ""})
    if (plan or {}).get("task_class"):
        row["task_class"] = str((plan or {}).get("task_class"))[:40]
    ms = max(0.0, float(elapsed_ms or 0))
    row["n"] = int(row.get("n") or 0) + 1
    if ok:
        row["ok"] = int(row.get("ok") or 0) + 1
    else:
        row["fail"] = int(row.get("fail") or 0) + 1
    row["avg_ms"] = round(((float(row.get("avg_ms") or 0)
                            * (row["n"] - 1) + ms) / row["n"]), 1)
    row["tokens"] = int(row.get("tokens") or 0) + int(tokens or 0)
    row["last_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    _save(root, data)
    # 2026-12-09 接线（阶段四）：顺带累积 task_class × model 的路由数据。
    #   与上面同一次调用、同一份 plan，不新增侵入点；任何异常都不影响原记录。
    try:
        # 双路导入：包内运行走相对导入；被当顶层模块导入（脚本/测试）时走绝对导入。
        #   只写相对导入会 ValueError 且被下面 except 吞掉，导致路由数据静默不落盘。
        try:
            from .route_stats import record_route as _record_route
        except (ImportError, ValueError):
            from route_stats import record_route as _record_route
        _p = plan or {}
        _model = ",".join(str(b) for b in (_p.get("backends") or [])) or ""
        # plan 常无 backends，此时用执行形态（mode|layers）做区分，
        # 否则路由统计会全部落在 unset 桶里，等于没有统计。
        _shape = "%s|%s" % (_p.get("mode") or "native",
                            ",".join(str(x) for x in (_p.get("layers") or [])))
        _record_route(root, _p.get("task_class") or "qa", _model, bool(ok),
                      elapsed_ms=ms, tokens=int(tokens or 0), shape=_shape)
    except Exception:
        pass
    return row


def snapshot(root) -> dict:
    data = _load(root)
    rows = list((data.get("modes") or {}).values())
    rows.sort(key=lambda r: (int(r.get("fail") or 0), -int(r.get("ok") or 0),
                             float(r.get("avg_ms") or 0)))
    return {"schema": "meta_dgtf.orchestration.stats.v1",
            "modes": rows[:20]}


def best(root, mode: str = "") -> dict:
    rows = [r for r in snapshot(root)["modes"]
            if not mode or str(r.get("mode")) == mode]
    return rows[0] if rows else {}
