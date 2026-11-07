# -*- coding: utf-8 -*-
"""人类签署通道：生成请求、记录签署、保留审计链。"""
from __future__ import annotations
import hashlib, json
from datetime import datetime
from pathlib import Path

LABELS = ("solved", "partial", "unsolved", "rejected")
LEDGER = Path("docs/human_signoff_ledger.json")


def make_request(pack: dict) -> dict:
    p = pack if isinstance(pack, dict) else {}
    answer = p.get("answer_summary") or p.get("standalone_answer") or p.get("answer") or ""
    if isinstance(answer, dict):
        answer = answer.get("answer") or answer.get("content") or answer.get("text")
    text = str(answer or "")
    h = hashlib.sha256((str(p.get("id") or "") + "\n" + text).encode("utf-8")).hexdigest()[:16]
    return {"schema": "dgtf.human_signoff_request.v1", "run_id": p.get("id"),
            "answer_sha": h, "question": p.get("question"),
            "allowed_labels": list(LABELS),
            "authority": "human_signoff", "status": "awaiting_human"}


def sign(request: dict, reviewer: str, label: str, comment: str = "",
         ledger_path=LEDGER) -> dict:
    if not str(reviewer or "").strip():
        raise ValueError("reviewer_required")
    if str(label) not in LABELS:
        raise ValueError("invalid_label")
    path = Path(ledger_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ledger = []
    if path.is_file():
        try:
            ledger = json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            ledger = []
    row = {"schema": "dgtf.human_signoff.v1", "run_id": request.get("run_id"),
           "answer_sha": request.get("answer_sha"), "reviewer": str(reviewer),
           "label": str(label), "comment": str(comment or ""),
           "signed_at": datetime.now().isoformat(timespec="seconds"),
           "authority": "human_signoff", "status": "signed"}
    ledger.append(row)
    path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    return row


def lookup(run_id: str, ledger_path=LEDGER) -> dict | None:
    path = Path(ledger_path)
    if not path.is_file():
        return None
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    for r in reversed(rows if isinstance(rows, list) else []):
        if r.get("run_id") == run_id:
            return r
    return None
