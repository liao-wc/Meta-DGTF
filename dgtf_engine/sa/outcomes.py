# -*- coding: utf-8 -*-
"""Business outcome KPI for SA's Douyin account (not capability score)."""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(p: str) -> dict:
    q = ROOT / p
    if not q.is_file():
        return {}
    try:
        return json.loads(q.read_text(encoding="utf-8"))
    except Exception:
        return {}


def summary() -> dict:
    approved = _load("docs/reports/douyin_first_approved_20261124.json")
    day2s = _load("docs/reports/douyin_day2_publish_sms_20261124.json")
    day2p = _load("docs/reports/douyin_day2_published_20261124.json")
    d2v = _load("docs/reports/douyin_day2_real_video_20261124.json")
    d3v = _load("docs/reports/douyin_day3_real_video_20261124.json")
    proof = _load("docs/reports/sa_capability_proof_20261124.json")
    gates = [d2v.get("gate_pass"), d3v.get("gate_pass")]
    published = (1 if approved.get("ok") else 0) + (1 if day2p.get("published") else 0)
    pending_sms = 0 if day2p.get("published") else (1 if day2s.get("human_action_required") else 0)
    gate_pass = sum(1 for g in gates if g)
    return {"ok": True, "schema": "dgtf.douyin_outcomes.v1",
            "at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
            "kpi": {"published_works": published,
                    "pending_publish": pending_sms,
                    "human_verification_blocked": pending_sms,
                    "content_gate_pass": gate_pass,
                    "content_gate_total": len(gates),
                    "capability_audit": (proof.get("audit") or {}).get("score")},
            "first_post": {"title": (approved.get("work") or {}).get("title"),
                           "status": (approved.get("work") or {}).get("status"),
                           "metrics": approved.get("metrics") or {},
                           "distribution": "流量减少（样本太小，先记录）"},
            "day2": {"title": day2p.get("title") or day2s.get("title"),
                     "status": day2p.get("status") or day2s.get("status"),
                     "published_at": day2p.get("published_at"),
                     "gate_score": d2v.get("score")},
            "day3": {"title": d3v.get("title"), "status": d3v.get("status"),
                     "gate_score": d3v.get("score")},
            "note": "能力分不等于业务结果；关注发布成功、验证阻塞、真实互动"}


__all__ = ["summary"]
