# -*- coding: utf-8 -*-
"""oracle 多来源融合：问题文本、子问题可判性、运行状态。"""
from typing import Any

from dgtf_engine.sa.v2_port.subgoal import infer_from_pack


def fuse_hints(hints: dict[str, str], weights: dict[str, float],
               fallback: str = "integration") -> dict[str, Any]:
    """按来源可靠性加权融合；票数不足时回退。"""
    votes: dict[str, float] = {}
    for src, need in (hints or {}).items():
        w = float((weights or {}).get(src, 1.0))
        votes[need] = votes.get(need, 0.0) + w
    if not votes:
        return {"schema": "dgtf.oracle_fusion.v1", "need": fallback,
                "confidence": 0.0, "votes": {}, "fallback": True}
    need = max(votes, key=votes.get)
    total = sum(votes.values()) or 1.0
    return {"schema": "dgtf.oracle_fusion.v1", "need": need,
            "confidence": round(votes[need] / total, 3), "votes": votes,
            "fallback": False}


def fuse_oracle_sources(pack: dict) -> dict[str, Any]:
    votes: dict[str, float] = {}
    srcs = []
    try:
        q = infer_from_pack(pack)
        votes[q["need"]] = votes.get(q["need"], 0.0) + 1.0
        srcs.append({"source": "problem_subgoals", "need": q["need"], "w": 1.0})
    except Exception:  # noqa: BLE001
        pass
    pools = (pack or {}).get("pools") or {}
    und = part = ans = 0
    for _k, pool in pools.items():
        if not isinstance(pool, dict):
            continue
        for sq in (pool.get("sub_questions") or []):
            if not isinstance(sq, dict):
                continue
            dec = str(sq.get("decidability") or "")
            und += dec == "undecidable"
            part += dec == "partial"
            ans += dec in ("decidable", "answered")
    if und > part + ans:
        need = "unknown"
    elif ans > part:
        need = "construct"
    else:
        need = "integration"
    votes[need] = votes.get(need, 0.0) + 1.2
    srcs.append({"source": "decidability", "need": need, "w": 1.2})
    st = ((pack.get("layer_scheduler") or {}).get("state") or {})
    if float(st.get("threads_both") or 0) > 0:
        need = "integration"
    elif float(st.get("answers1") or 0) > float(st.get("unknown_n") or 0):
        need = "construct"
    else:
        need = "unknown"
    votes[need] = votes.get(need, 0.0) + 1.0
    srcs.append({"source": "runtime_state", "need": need, "w": 1.0})
    need = max(votes, key=votes.get)
    total = sum(votes.values()) or 1.0
    return {"schema": "dgtf.oracle_sources.v1", "need": need,
            "confidence": round(votes[need] / total, 3),
            "votes": votes, "sources": srcs}
