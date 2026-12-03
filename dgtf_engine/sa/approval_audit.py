# -*- coding: utf-8 -*-
"""DSH user-approval 的 SA 审计适配：读取审批记录，供 App/运维查看。"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APPROVAL_REL = Path("dgtf_memory") / "autonomy" / "approvals.json"


def _path(root=None) -> Path:
    return Path(root or ROOT) / APPROVAL_REL


def _all(root=None) -> list:
    try:
        p = _path(root)
        if not p.is_file():
            return []
        obj = json.loads(p.read_text(encoding="utf-8"))
        items = (obj or {}).get("items") or []
        return [dict(x) for x in items if isinstance(x, dict)]
    except Exception:
        return []


def history(root=None, limit=50, status="") -> dict:
    try:
        cap = max(1, min(500, int(limit or 50)))
    except (TypeError, ValueError):
        cap = 50
    st = str(status or "").strip().lower()
    rows = [x for x in _all(root) if not st or str(x.get("status") or "") == st]
    rows.sort(key=lambda x: float(x.get("decided_at") or x.get("created") or 0),
              reverse=True)
    out = []
    for x in rows[:cap]:
        out.append({
            "approval_id": str(x.get("approval_id") or ""),
            "goal_id": str(x.get("goal_id") or ""),
            "goal_title": str(x.get("goal_title") or "")[:200],
            "status": str(x.get("status") or ""),
            "risk": str(x.get("risk") or ""),
            "matches": list(x.get("matches") or [])[:10],
            "command": str(x.get("command") or "")[:1000],
            "created": x.get("created"),
            "decided_at": x.get("decided_at"),
            "decided_by": str(x.get("decided_by") or ""),
        })
    return {"ok": True, "items": out, "count": len(out),
            "total": len(rows), "limit": cap, "status": st}


def summary(root=None) -> dict:
    rows = _all(root)
    by = {}
    for x in rows:
        s = str(x.get("status") or "unknown")
        by[s] = by.get(s, 0) + 1
    return {"ok": True, "total": len(rows), "by_status": by,
            "pending": by.get("pending", 0)}


def clear_decided(root=None, keep_pending: bool = True) -> dict:
    """删除已决审批记录；默认保留 pending。"""
    p = _path(root)
    rows = _all(root)
    if keep_pending:
        keep = [x for x in rows if str(x.get("status") or "") == "pending"]
    else:
        keep = []
    removed = max(0, len(rows) - len(keep))
    try:
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps({"schema": "meta_dgtf.autonomy.approvals.v1",
                                   "items": keep}, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(p)
    except Exception:
        return {"ok": False, "removed": 0}
    return {"ok": True, "removed": removed, "remaining": len(keep)}
