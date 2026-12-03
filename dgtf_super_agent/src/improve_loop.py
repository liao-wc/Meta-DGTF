"""Auto-queue the next improvement mission after repeated failure."""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path


def _signature(text):
    text = re.sub(r"\d+", "N", str(text or "").lower())
    text = re.sub(r"verify_missing:[^\s]+", "verify_missing", text)
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def _marker(root):
    d = Path(root) / "dgtf_memory"
    d.mkdir(parents=True, exist_ok=True)
    return d / "self_improve_auto.json"


def _load_marker(root):
    try:
        return json.loads(_marker(root).read_text(encoding="utf-8"))
    except Exception:
        return {}


def maybe_queue(root, mission=None):
    marker = _load_marker(root)
    now = time.time()
    if float(marker.get("last_at") or 0) + 300 > now:
        return {"ok": True, "queued": False, "reason": "cooldown"}
    try:
        from dgtf_engine.sa.mission import list_missions
        if any(m.get("status") in ("queued", "running")
               and (m.get("config") or {}).get("source") == "critique"
               for m in list_missions(root, 50)):
            return {"ok": True, "queued": False, "reason": "improvement_pending"}
    except Exception:
        pass
    try:
        from dgtf_engine.sa.proposals import list_proposals
        if any(p.get("status") == "open"
               for p in list_proposals(root, 50).get("proposals") or []):
            return {"ok": True, "queued": False, "reason": "open_proposal"}
    except Exception:
        pass
    try:
        from dgtf_engine.sa.critique import improvement_goal
        goal = improvement_goal(root)
    except Exception:
        goal = None
    if not goal:
        return {"ok": True, "queued": False, "reason": "no_failure"}
    sig = _signature(goal)
    if (str(marker.get("signature") or "") == sig
            and now - float(marker.get("last_at") or 0) < 1800):
        return {"ok": True, "queued": False, "reason": "same_failure"}
    try:
        from dgtf_engine.sa.mission import create
        row = create(root, goal, max_attempts=1, permission="read-only",
                     max_wall=180,
                     config={"source": "critique", "adaptive_retry": False,
                             "executor": "answer"}, priority=5)
        _marker(root).write_text(
            json.dumps({"last_at": now, "mission_id": row.get("id"),
                        "signature": sig},
                       ensure_ascii=False, indent=1), encoding="utf-8")
        return {"ok": True, "queued": True, "mission": row}
    except Exception as exc:
        return {"ok": False, "queued": False, "error": str(exc)}