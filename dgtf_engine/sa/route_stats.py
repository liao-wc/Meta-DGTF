# -*- coding: utf-8 -*-
"""阶段四：任务类型 × 模型 的路由统计与建议（纯数据层，不自动改路由）。

与 orchestration_stats 的分工：
- orchestration_stats 统计 mode|layers 维度的运行表现（既有）；
- 本模块统计 task_class × model 维度的收敛质量，供路由决策参考。

设计约束：
- 只累积与建议，**不自动改写 mode/backends**（与阶段三「只加只读字段」同口径）；
- 样本不足时明确返回 ready=False，绝不用 2、3 条数据编排名；
- 数据文件损坏视同空库，不抛异常；
- 全部纯函数 + 单调写入，可用假数据单测。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

SCHEMA = "meta_dgtf.route_stats.v1"
MIN_SAMPLES = 5
CACHE_DIR = Path("dgtf_memory") / "autonomy"
FILE = "route_stats.json"
MAX_ROWS = 400


def _path(root) -> Path:
    return Path(root).resolve() / CACHE_DIR / FILE


def _load(root) -> dict:
    try:
        d = json.loads(_path(root).read_text(encoding="utf-8"))
        if isinstance(d, dict) and isinstance(d.get("routes"), dict):
            return d
    except Exception:
        pass
    return {"schema": SCHEMA, "routes": {}}


def _save(root, data: dict) -> None:
    p = _path(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        os.replace(str(tmp), str(p))
    except Exception:
        pass


def route_key(task_class, identity) -> str:
    return "%s|%s" % (str(task_class or "qa")[:40], str(identity or "unset")[:60])


def resolve_identity(model, shape="") -> tuple:
    """模型名优先；缺失时退化为执行形态（mode|layers）。

    返回 (identity, identity_kind)。**不伪装成模型名**：kind 明确区分
    model / shape / unset，避免「统计里全是某个模型」的假象。
    """
    m = str(model or "").strip()
    if m and m.lower() != "unset":
        return m[:60], "model"
    s = str(shape or "").strip()
    if s:
        return s[:60], "shape"
    return "unset", "unset"


def record_route(root, task_class, model, ok, elapsed_ms=0.0, tokens=0,
                 rounds=1, gate="", shape="") -> dict:
    """记录一次「任务类型 × 路由标识」的收敛结果。返回该桶的最新记录。

    shape 是执行形态（如 "native|1,all"）：plan 里没有模型名时用它做区分，
    否则所有记录都会挤在 unset 桶里，统计形同虚设。
    """
    data = _load(root)
    ident, kind = resolve_identity(model, shape)
    k = route_key(task_class, ident)
    row = data["routes"].get(k) or {
        "task_class": str(task_class or "qa")[:40],
        "model": ident,
        "identity_kind": kind,
        "n": 0, "ok": 0, "fail": 0, "avg_ms": 0.0,
        "tokens": 0, "rounds_sum": 0, "gate_pass": 0, "gate_fail": 0,
        "last_at": ""}
    ms = max(0.0, float(elapsed_ms or 0))
    n = int(row.get("n") or 0) + 1
    row["n"] = n
    row["ok"] = int(row.get("ok") or 0) + (1 if ok else 0)
    row["fail"] = int(row.get("fail") or 0) + (0 if ok else 1)
    row["avg_ms"] = round((float(row.get("avg_ms") or 0) * (n - 1) + ms) / n, 1)
    row["tokens"] = int(row.get("tokens") or 0) + int(tokens or 0)
    row["rounds_sum"] = int(row.get("rounds_sum") or 0) + max(1, int(rounds or 1))
    if gate:
        if ok:
            row["gate_pass"] = int(row.get("gate_pass") or 0) + 1
        else:
            row["gate_fail"] = int(row.get("gate_fail") or 0) + 1
    row["last_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    data["routes"][k] = row
    if len(data["routes"]) > MAX_ROWS:
        # 只保留最近活跃的 MAX_ROWS 个桶，避免文件无限增长
        keep = sorted(data["routes"].items(),
                      key=lambda kv: str(kv[1].get("last_at") or ""))[-MAX_ROWS:]
        data["routes"] = dict(keep)
    _save(root, data)
    return row


def _score(row: dict) -> dict:
    n = max(1, int(row.get("n") or 0))
    fail_rate = float(row.get("fail") or 0) / n
    avg_rounds = float(row.get("rounds_sum") or 0) / n
    return {
        "fail_rate": round(fail_rate, 3),
        "avg_rounds": round(avg_rounds, 2),
        "avg_ms": round(float(row.get("avg_ms") or 0), 1),
        "tokens": int(row.get("tokens") or 0),
        "samples": n,
        # 排序键：失败率 → 平均轮数 → 平均耗时 → token
        "sort_key": (round(fail_rate, 3), round(avg_rounds, 2),
                     round(float(row.get("avg_ms") or 0), 1),
                     int(row.get("tokens") or 0)),
    }


def aggregate(root, task_class="") -> dict:
    """按任务类型聚合；不传 task_class 返回全部。"""
    data = _load(root)
    cls = str(task_class or "")
    rows = []
    for row in (data.get("routes") or {}).values():
        if cls and str(row.get("task_class")) != cls:
            continue
        r = dict(row)
        r.update(_score(r))
        rows.append(r)
    rows.sort(key=lambda r: r.get("sort_key") or ())
    return {"schema": SCHEMA, "task_class": cls, "rows": rows,
            "total_samples": sum(int(r.get("samples") or 0) for r in rows)}


def recommend(root, task_class, min_samples=MIN_SAMPLES) -> dict:
    """给出该任务类型的模型排序建议。

    样本不足 → ready=False（不编排名）。这是本模块的核心纪律：
    2、3 条数据看起来能排序，但那是噪声。
    """
    agg = aggregate(root, task_class)
    rows = agg.get("rows") or []
    usable = [r for r in rows if int(r.get("samples") or 0) >= max(1, int(min_samples))]
    total = int(agg.get("total_samples") or 0)
    if not usable:
        return {"ready": False, "reason": "insufficient_samples",
                "task_class": str(task_class), "min_samples": int(min_samples),
                "samples": total, "rows": len(rows)}
    best = usable[0]
    return {
        "ready": True,
        "task_class": str(task_class),
        "min_samples": int(min_samples),
        "best": {"model": best.get("model"),
                 "fail_rate": best.get("fail_rate"),
                 "avg_rounds": best.get("avg_rounds"),
                 "avg_ms": best.get("avg_ms"),
                 "samples": best.get("samples")},
        "ranking": [{"model": r.get("model"), "fail_rate": r.get("fail_rate"),
                     "avg_rounds": r.get("avg_rounds"),
                     "samples": r.get("samples")} for r in usable],
        "reason": "ranked_by_fail_rate_then_rounds_then_latency",
    }


def snapshot(root) -> dict:
    """给 UI/审计用的紧凑视图。"""
    agg = aggregate(root)
    return {"schema": SCHEMA, "routes": len(agg.get("rows") or []),
            "total_samples": agg.get("total_samples"), "rows": agg.get("rows") or []}
