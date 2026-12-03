# -*- coding: utf-8 -*-
"""L6 输出调度层：collect → select → synthesize → constrain → verify → render。

默认 hybrid：主答案不改写；只有确有“可引用证据/显式不确定性/显式动作”时
才追加补充段。纯对话因此逐字保持后端原答案。
"""
from __future__ import annotations

import re

from dgtf_engine.sa.arch import contracts

PROCESS_MARKERS = ("我先", "我将", "正在", "我现在", "接下来我",
                   "先列出", "先读取", "我先按", "先调用")
_PLACEHOLDER_RE = re.compile(
    r"^(?:mission|dry-run|演练|fallback)[^\n]{0,80}(?:done|完成|ok)$",
    re.IGNORECASE)


def looks_process(text: str) -> bool:
    t = str(text or "").strip()
    return bool(t) and any(m in t for m in PROCESS_MARKERS)


def looks_placeholder(text: str) -> bool:
    t = str(text or "").strip()
    return bool(t) and (_PLACEHOLDER_RE.match(t) is not None)


def _lane_map(engine_result: dict) -> dict:
    return dict((engine_result or {}).get("lanes") or {})


def _citations(evidence) -> list:
    out = []
    for x in (evidence or []):
        if isinstance(x, dict):
            url = str(x.get("url") or x.get("citation") or "").strip()
            if url:
                out.append(url)
        elif isinstance(x, str) and x.startswith(("http://", "https://")):
            out.append(x)
    return out[:20]


def _uncertainty(engine_result: dict) -> list:
    meta = dict((engine_result or {}).get("meta") or {})
    raw = meta.get("uncertainty")
    out = []
    if isinstance(raw, list):
        out.extend(str(x)[:300] for x in raw if str(x).strip())
    elif str(raw or "").strip():
        out.append(str(raw)[:300])
    status = str((engine_result or {}).get("stop_reason") or "")
    if status in ("blocked", "audit_blocked", "published_blocked", "timeout"):
        out.append("执行状态：" + status)
    return out[:12]


def _actions(engine_result: dict) -> list:
    meta = dict((engine_result or {}).get("meta") or {})
    raw = meta.get("actions")
    if not isinstance(raw, list):
        return []
    return [str(x)[:300] for x in raw if str(x).strip()][:20]


def schedule(engine_result: dict, mode: str = "hybrid") -> dict:
    m = str(mode or "hybrid").lower()
    if m not in ("shadow", "full", "lean", "hybrid", "replace"):
        m = "hybrid"
    lanes = _lane_map(engine_result)
    lane1 = str((lanes.get("1") or {}).get("output") or "")
    primary = str((engine_result or {}).get("answer") or lane1 or "").strip()
    evidence_all = list((engine_result or {}).get("evidence") or [])
    citations = _citations(evidence_all)
    uncertainty = _uncertainty(engine_result)
    actions = _actions(engine_result)

    stages = {}
    stages["collect"] = {
        "lanes": sorted(lanes),
        "chars": sum(len(str((v or {}).get("output") or ""))
                     for v in lanes.values()),
        "evidence_n": len(evidence_all),
    }
    stages["select"] = {
        "source": "engine_answer" if (engine_result or {}).get("answer")
        else ("lane:1" if lane1 else "none"),
        "chars": len(primary),
    }
    stages["synthesize"] = {
        "primary_chars": len(primary), "citations_n": len(citations),
        "uncertainty_n": len(uncertainty), "actions_n": len(actions),
        "mode": "extractive_only",
    }

    notes = []
    if not primary:
        notes.append("无主答案，保留空结论")
    if not citations:
        notes.append("无可引用证据，不能标 verified")
    if not uncertainty:
        notes.append("无显式不确定性")
    stages["constrain"] = {"notes": notes}

    verified = bool(primary) and not looks_process(primary) and not looks_placeholder(primary)
    stages["verify"] = {
        "status": "pass" if verified else "fail",
        "answer_present": bool(primary),
        "process_only": looks_process(primary),
        "placeholder": looks_placeholder(primary),
        "truthfulness": "extractive_only; unverified",
    }

    def _sections(include_empty: bool = False) -> str:
        parts = [primary or "（未形成可读结论）"]
        if citations:
            parts += ["", "## 补充证据", ""] + ["- " + x for x in citations]
        if uncertainty:
            parts += ["", "## 补充不确定性", ""] + ["- " + x for x in uncertainty]
        if actions:
            parts += ["", "## 补充动作", ""] + ["- " + x for x in actions]
        if include_empty and not (citations or uncertainty or actions):
            parts += ["", "## 证据", "", "- 无", "", "## 不确定性", "", "- 无显式不确定性"]
        return "\n".join(parts).strip()

    if m == "shadow":
        final = primary
        replace_v2 = False
    elif m in ("full", "lean"):
        final = _sections(include_empty=(m == "full"))
        replace_v2 = False
    elif m == "replace":
        final = _sections(include_empty=False)
        replace_v2 = True
    else:  # hybrid
        final = _sections(include_empty=False) if (citations or uncertainty or actions) else primary
        replace_v2 = False

    stages["render"] = {"chars": len(final), "mode": m,
                        "replace_v2": bool(replace_v2)}
    kernel_meta = {}
    try:
        meta = dict((engine_result or {}).get("meta") or {})
        pack_data = meta.get("kernel_pack")
        if isinstance(pack_data, dict):
            from dgtf_engine.sa.arch import kernel as _kernel
            ks = _kernel.output_schedule(pack_data, mode=m)
            kernel_meta = {
                "schema": str(ks.get("schema") or ""),
                "mode": str(ks.get("mode") or ""),
                "answer_chars": len(str(ks.get("answer") or "")),
                "source_schema": str(((ks.get("source") or {}).get("schema")) or ""),
            }
            if not final and str(ks.get("answer") or "").strip():
                final = str(ks.get("answer") or "")
                kernel_meta["used_as_fallback"] = True
    except Exception as exc:  # noqa: BLE001
        kernel_meta = {"error": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
    return {
        "schema": contracts.OUTPUT_SCHEMA,
        "mode": m,
        "primary": primary,
        "final": final,
        "evidence": citations,
        "evidence_n": len(evidence_all),
        "uncertainty": uncertainty,
        "actions": actions,
        "stages": stages,
        "verified": bool(verified),
        "process_only": looks_process(primary),
        "placeholder": looks_placeholder(primary),
        "kernel": kernel_meta,
        "note": "只调度/抽取，不生成新事实；hybrid 默认不改写主答案",
    }