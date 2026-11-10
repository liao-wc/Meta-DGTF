# -*- coding: utf-8 -*-
"""Adapt a real production engine packed artifact into unified V2 state."""
import json
from pathlib import Path

from .execution_state import (add_event, new_execution, set_agent_phase,
                              set_mainchain_layers, set_review, snapshot)


def load_packed(path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8", errors="replace"))


def review_packed(out: dict) -> dict:
    """Deterministic structural review of a production artifact."""
    answer = str((out or {}).get("answer") or "").strip()
    layers = list(((out or {}).get("execution") or {}).get("mainchain", {}).get("layers") or [])
    missing = []
    hints = []
    if not answer:
        missing.append("最终答案为空")
        hints.append("检查 self_text / 最终答案是否落盘")
    if not layers:
        missing.append("主链层为空")
        hints.append("检查 route/views 是否记录层级")
    negative = bool(missing)
    review = ("复核未通过：" + "；".join(missing) + "。") if negative else (
        "复核通过：生产产物包含最终答案与 %d 个主链层，结构完整。" % len(layers))
    return {"ok": not negative, "negative": negative, "review": review,
            "missing": missing, "repair_hints": hints, "layers": layers,
            "answer_chars": len(answer)}


def build_from_packed(packed: dict, run_id: str = "") -> dict:
    packed = dict(packed or {})
    question = str(packed.get("question") or "")
    ex = new_execution(run_id or "production")
    route = packed.get("route") or []
    if isinstance(route, str):
        route = [route]
    views = packed.get("views") or {}
    layers = [str(x) for x in route] or [str(x) for x in (views.keys() if isinstance(views, dict) else [])]
    for layer in layers:
        set_agent_phase(ex, layer, "production",
                        {"source": "Meta-DGTF-V2.4.1", "entry": layer})
    closure = packed.get("all_closure") or packed.get("closure") or {}
    if not isinstance(closure, dict):
        closure = {"value": str(closure)}
    set_mainchain_layers(ex, layers, closure)
    add_event(ex, "production", "packed",
              {"version": "V2.4.1", "question": question[:500],
               "layers": layers, "rounds": packed.get("rounds")})
    out = {"schema": "meta_dgtf.execution_state.v1",
           "run_id": ex["run_id"], "question": question,
           "answer": str(packed.get("self_text") or "")[:4000],
           "execution": snapshot(ex), "source": "production_packed"}
    review = review_packed(out)
    out["review"] = review
    set_review(ex, review, plane="mainchain")
    out["execution"] = snapshot(ex)
    return out


def find_latest_packed(outputs_dir) -> Path | None:
    root = Path(outputs_dir)
    files = sorted(root.glob("*.packed.json"), key=lambda p: p.stat().st_mtime,
                   reverse=True)
    return files[0] if files else None
