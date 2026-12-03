# -*- coding: utf-8 -*-
"""Attribute engine/SA result failures to specific layers/lanes.

The engine contract is 11 layers; SA sa_core emits lanes. Both are normalized
to a compact chain: {layer, title, status, tool_events}.
"""
from __future__ import annotations

_FAIL = {"error", "failed", "blocked", "exception"}


def chain(result: dict) -> list:
    rr = (result or {}).get("result") or (result or {})
    raw = (rr.get("layers") if isinstance(rr, dict) else None)         or (rr.get("lanes") if isinstance(rr, dict) else None) or {}
    out = []
    if isinstance(raw, dict):
        for k, v in raw.items():
            if isinstance(v, dict):
                out.append({
                    "layer": str(k),
                    "title": str(v.get("title") or "")[:60],
                    "status": str(v.get("status") or "")[:30],
                    "tool_events": int(v.get("tool_events") or 0),
                })
            else:
                out.append({"layer": str(k), "title": "",
                            "status": str(v)[:30], "tool_events": 0})
    elif isinstance(raw, list):
        for i, v in enumerate(raw):
            if isinstance(v, dict):
                out.append({
                    "layer": str(v.get("id") or v.get("layer") or i + 1),
                    "title": str(v.get("title") or "")[:60],
                    "status": str(v.get("status") or "")[:30],
                    "tool_events": int(v.get("tool_events") or 0),
                })
            else:
                out.append({"layer": str(i + 1), "title": "",
                            "status": str(v)[:30], "tool_events": 0})
    return out[:11]


def attribute(result: dict) -> dict:
    rows = chain(result)
    failed = [r for r in rows
              if str(r.get("status") or "").lower() in _FAIL]
    empty = [r for r in rows
             if int(r.get("tool_events") or 0) == 0
             and str(r.get("status") or "").lower() not in ("done", "ok", "")]
    return {
        "schema": "dnt_layer_attribution_v1",
        "layers": rows,
        "failed_layers": failed,
        "tool_empty_layers": empty,
        "ok": not failed,
        "summary": ("失败层：" + ",".join(r["layer"] for r in failed)
                    if failed else ""),
    }
