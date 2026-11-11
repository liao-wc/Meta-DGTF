"""Open proposals produced by self-improvement missions."""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path


def _path(root):
    d = Path(root) / "dgtf_memory"
    d.mkdir(parents=True, exist_ok=True)
    return d / "self_improvement_proposals.jsonl"


def _outcomes_path(root):
    d = Path(root) / "dgtf_memory"
    d.mkdir(parents=True, exist_ok=True)
    return d / "self_improvement_outcomes.jsonl"


def _load(root):
    p = _path(root)
    rows = []
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


def _save(root, rows):
    p = _path(root)
    tmp = p.with_suffix(".tmp")
    tmp.write_text("".join(json.dumps(x, ensure_ascii=False) + chr(10)
                           for x in rows), encoding="utf-8")
    tmp.replace(p)


def _signature(mission):
    cfg = mission.get("config") or {}
    text = "|".join(str(x or "") for x in (
        mission.get("goal"), mission.get("error"),
        cfg.get("assessment"), cfg.get("source"))).lower()
    text = re.sub(r"verify_missing:[^\s|]+", "verify_missing", text)
    text = re.sub(r"\d+", "N", text)
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def record_from_mission(root, mission):
    if not mission:
        return None
    cfg = mission.get("config") or {}
    if str(cfg.get("source") or "") != "critique":
        return None
    if str(mission.get("status")) != "done":
        return None
    mid = str(mission.get("id") or "")
    if not mid:
        return None
    rows = _load(root)
    if any(str(x.get("mission_id")) == mid for x in rows):
        return None
    sig = _signature(mission)
    now = time.time()
    for x in rows:
        if (str(x.get("signature") or "") == sig
                and str(x.get("status")) in ("open", "resolved")
                and now - float(x.get("at") or 0) < 7 * 86400):
            x["duplicate_count"] = int(x.get("duplicate_count") or 0) + 1
            x["last_duplicate_at"] = now
            _save(root, rows)
            return {"id": x.get("id"), "deduplicated": True}
    rec = {"id": "prop-" + mid.replace("mission-", ""),
           "mission_id": mid, "at": now, "status": "open",
           "signature": sig,
           "source_assessment": str(cfg.get("assessment") or ""),
           "content": str(mission.get("result") or "")[:8000]}
    with open(_path(root), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + chr(10))
    return rec


def list_proposals(root, limit=50):
    rows = _load(root)
    return {"ok": True, "n": len(rows),
            "proposals": rows[-max(1, int(limit or 50)):]}


def resolve(root, proposal_id, status="resolved"):
    rows = _load(root)
    hit = None
    for r in rows:
        if str(r.get("id")) == str(proposal_id):
            r["status"] = str(status or "resolved")
            r["resolved_at"] = time.time()
            hit = r
            break
    if hit:
        _save(root, rows)
        try:
            with open(_outcomes_path(root), "a", encoding="utf-8") as fh:
                fh.write(json.dumps({
                    "proposal_id": hit.get("id"),
                    "status": hit.get("status"),
                    "signature": hit.get("signature"),
                    "duplicate_count": hit.get("duplicate_count") or 0,
                    "at": time.time()}, ensure_ascii=False) + chr(10))
        except Exception:
            pass
    return {"ok": bool(hit), "proposal": hit}
