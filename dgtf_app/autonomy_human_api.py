# -*- coding: utf-8 -*-
"""Human collaboration + external outbox endpoints for autonomy API."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def human_pending() -> dict:
    from dgtf_engine.sa.autonomy.human_channel import HumanChannel
    hc = HumanChannel(ROOT)
    items = hc.pending()
    return {"ok": True, "pending": items, "count": len(items)}


def approvals_pending() -> dict:
    from dgtf_engine.sa.autonomy.safety import ApprovalStore
    items = ApprovalStore(ROOT).pending()
    return {"ok": True, "pending": items, "count": len(items)}


def external_tail(limit: int = 30) -> dict:
    p = ROOT / "dgtf_memory" / "autonomy" / "outbox_external.jsonl"
    rows = []
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
        for line in lines[-max(1, int(limit or 30)):]:
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    except Exception:
        pass
    return {"ok": True, "deliveries": rows}


def answer_question(data: dict) -> dict:
    from dgtf_engine.sa.autonomy.human_channel import HumanChannel
    hc = HumanChannel(ROOT)
    qid = str((data or {}).get("qid") or "")
    text = str((data or {}).get("answer") or "")
    if not qid or not text:
        return {"ok": False, "error": "qid_and_answer_required"}
    rec = hc.answer(qid, text, "app")
    return {"ok": bool(rec), "item": rec}


def reject_question(data: dict) -> dict:
    from dgtf_engine.sa.autonomy.human_channel import HumanChannel
    hc = HumanChannel(ROOT)
    qid = str((data or {}).get("qid") or "")
    return {"ok": bool(hc.reject(qid, "app"))}


def decide_approval(data: dict) -> dict:
    from dgtf_engine.sa.autonomy.safety import ApprovalStore
    st = ApprovalStore(ROOT)
    rec = st.decide(str((data or {}).get("approval_id") or ""),
                    bool((data or {}).get("approve")), "app")
    return {"ok": bool(rec), "approval": rec}
