# -*- coding: utf-8 -*-
"""张力强度 T：把 `&` 从布尔信号升级为可计算强度（纯函数）。

设计约束（见 docs/plans/20261214_dgtf_alignment/D_tension_scheduler_design.md）：
- 只读结构化计数与数值，不读答案文本；
- 不写任何产物、不发网络、不依赖 LLM；
- 缺信号时记入 ``missing``，不把“没读到”静默当成 0。
"""
from __future__ import annotations

from typing import Any

BANDS = ("low", "mid", "high")
DEFAULT_WEIGHTS = {"c": 0.30, "w": 0.15, "u": 0.15,
                   "b": 0.15, "e": 0.10, "s": 0.15}
HIGH_THRESHOLD = 0.66
LOW_THRESHOLD = 0.33
DEFAULT_HYSTERESIS = 0.08


def _as_dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list:
    return list(value) if isinstance(value, (list, tuple)) else []


def _num(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def compute_tension(state: dict | None = None, view: dict | None = None,
                    weights: dict | None = None) -> dict[str, Any]:
    """计算张力强度 T ∈ [0,1]。

    ``state`` 用 ``threads_both`` / ``unknown_n``；``view`` 用
    ``argument_graph`` / ``answer_quality`` / ``round_log`` / ``debt_count``。
    """
    st = _as_dict(state)
    v = _as_dict(view)
    w = dict(DEFAULT_WEIGHTS)
    w.update({k: _num(x) for k, x in _as_dict(weights).items()
              if k in DEFAULT_WEIGHTS})
    missing: list[str] = []

    graph = _as_dict(v.get("argument_graph"))
    if graph:
        defeated = _as_list(graph.get("defeated"))
        undecided = _as_list(graph.get("undecided"))
        c = _clamp((len(defeated) + len(undecided)) / 6.0)
    else:
        missing.append("argument_graph")
        c = 0.0

    threads = st.get("threads_both")
    if threads is None:
        threads = len(_as_list(v.get("threads")))
    tw = _clamp(_int(threads) / 5.0)

    unknown = st.get("unknown_n")
    if unknown is None:
        unknown = len(_as_list(v.get("suspensions")))
    u = _clamp(_int(unknown) / 8.0)

    debt = v.get("debt_count")
    if debt is None:
        debt = len(_as_list(v.get("debt_set") or v.get("deferrals")))
    b = _clamp(_int(debt) / 5.0)

    aq = str(v.get("answer_quality") or st.get("answer_quality") or "")
    e = 1.0 if aq == "needs_evidence" else 0.0
    if not aq:
        missing.append("answer_quality")

    log = _as_list(v.get("round_log"))
    if log and isinstance(log[-1], dict):
        new = (_int(log[-1].get("new_amps"))
               + _int(log[-1].get("new_threads")))
        s = _clamp(1.0 - new / 3.0)
    else:
        missing.append("round_log")
        s = 0.0

    score = _clamp(c * w["c"] + tw * w["w"] + u * w["u"]
                   + b * w["b"] + e * w["e"] + s * w["s"])
    return {
        "score": round(score, 4),
        "inputs": {"c": round(c, 4), "w": round(tw, 4),
                   "u": round(u, 4), "b": round(b, 4),
                   "e": round(e, 4), "s": round(s, 4)},
        "missing": missing,
        "weights": dict(w),
    }


def band_for(score: float, previous: str = "low", *,
             high: float = HIGH_THRESHOLD, low: float = LOW_THRESHOLD,
             hysteresis: float = DEFAULT_HYSTERESIS) -> str:
    """带滞回的档位判定：进入/退出阈值不同，避免 0.65/0.67 抖动。"""
    s = _clamp(_num(score))
    prev = previous if previous in BANDS else "low"
    h = max(0.0, _num(hysteresis))
    if prev == "high":
        if s < low:
            return "low"
        return "mid" if s < high - h else "high"
    if prev == "low":
        if s >= high:
            return "high"
        return "mid" if s > low + h else "low"
    if s >= high:
        return "high"
    if s < low:
        return "low"
    return "mid"


def temperature_for(stage: str, band: str, base: float = 0.6, *,
                    qtype: str = "", cap: float = 0.85,
                    delta: float = 0.10) -> float:
    """只给 0/both 升温；1/all 与 fact 题恒基线。"""
    base = _num(base)
    if stage not in ("0", "both") or str(qtype) == "fact":
        return base
    if band != "high":
        return base
    return min(_num(cap), base + _num(delta))


def min_gain_for(band: str) -> float:
    """高张力时更愿意继续（降低“不涨就停”的门槛）。"""
    return 0.05 if band == "high" else 0.10


def plan_actions(band: str, *, rounds_locked: bool = False,
                 budget_ok: bool = True, has_both: bool = False,
                 qtype: str = "") -> list[dict[str, Any]]:
    """把档位翻译成可审计动作；预算不足时整体降级为记录。"""
    if band not in BANDS:
        band = "low"
    if band == "low":
        return [{"action": "stop", "value": "allow",
                 "why": "T<%.2f" % LOW_THRESHOLD}]
    if band == "mid":
        return []
    if not budget_ok:
        return [{"action": "downgrade",
                 "why": "budget exhausted; tension actions suppressed"}]
    acts: list[dict[str, Any]] = []
    if rounds_locked:
        acts.append({"action": "rounds_extra", "n": 0,
                     "why": "rounds_locked"})
    else:
        acts.append({"action": "rounds_extra", "n": 1,
                     "why": "T>=%.2f" % HIGH_THRESHOLD})
    if not has_both:
        acts.append({"action": "add_layer", "layer": "both",
                     "why": "T>=%.2f and both missing" % HIGH_THRESHOLD})
    for stage in ("0", "both"):
        acts.append({"action": "temperature", "stage": stage,
                     "to": temperature_for(stage, band, qtype=qtype),
                     "why": "high tension (0/both only)"})
    acts.append({"action": "min_gain", "value": min_gain_for(band),
                 "why": "high tension: keep going"})
    acts.append({"action": "stop", "value": "defer",
                 "why": "wait for both"})
    return acts
