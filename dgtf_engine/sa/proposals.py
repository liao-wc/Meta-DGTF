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


def backfill_signatures(root):
    """Fill signatures for legacy proposals from their mission records."""
    rows = _load(root)
    changed = False
    for row in rows:
        if row.get("signature"):
            continue
        mid = str(row.get("mission_id") or "")
        if not mid:
            continue
        try:
            from dgtf_super_agent.src.mission import get
            m = get(root, mid)
            if m:
                row["signature"] = _signature(m)
                changed = True
        except Exception:
            pass
    if changed:
        _save(root, rows)
    return {"ok": True, "updated": changed, "n": len(rows)}


def dedupe_history(root):
    """Merge legacy proposals that share the same failure signature."""
    rows = _load(root)
    groups = {}
    order = []
    for row in rows:
        sig = str(row.get("signature") or row.get("id") or "")
        if sig not in groups:
            groups[sig] = []
            order.append(sig)
        groups[sig].append(row)
    merged = []
    changed = False
    for sig in order:
        group = groups[sig]
        keep = group[0]
        if len(group) > 1:
            changed = True
            keep["duplicate_count"] = (int(keep.get("duplicate_count") or 0)
                                       + len(group) - 1)
            keep["merged_ids"] = [r.get("id") for r in group[1:]]
            if any(r.get("status") == "open" for r in group):
                keep["status"] = "open"
        merged.append(keep)
    if changed:
        _save(root, merged)
    return {"ok": True, "merged": changed, "n": len(merged)}


def _actions_path(root):
    d = Path(root) / "dgtf_memory"
    d.mkdir(parents=True, exist_ok=True)
    return d / "improvement_actions.jsonl"


def _extract_actions(content, limit=3):
    numbered = []
    bullets = []
    skip = ("失败目标", "失败评估", "错误：", "已有建议",
            "请分析以下", "失败分析", "注：")
    for line in str(content or "").splitlines():
        raw = line.strip()
        if not raw:
            continue
        clean = raw.replace("**", "").strip()
        if clean.startswith(skip):
            continue
        if re.match(r"^\d+[.)、]\s*", clean):
            txt = re.sub(r"^\d+[.)、]\s*", "", clean).strip()
            if 8 <= len(txt) <= 260 and txt not in numbered:
                numbered.append(txt)
        elif re.match(r"^[-*#]\s*", clean):
            txt = re.sub(r"^[-*#]+\s*", "", clean).strip()
            if (8 <= len(txt) <= 260 and txt not in bullets
                    and any(k in txt for k in ("建议", "检查", "补全",
                                               "调整", "证据", "验收"))):
                bullets.append(txt)
    out = numbered if numbered else bullets
    return out[:max(1, int(limit or 3))]


def sync_actions_to_memory(root):
    try:
        from dgtf_super_agent.src.global_memory import GlobalMemory
        gm = GlobalMemory(root)
        rows = gm._load()
        known = {str(r.get("task") or "") for r in rows}
        added = 0
        acts = []
        ap = _actions_path(root)
        if ap.is_file():
            for line in ap.read_text(encoding="utf-8", errors="replace").splitlines():
                try:
                    acts.append(json.loads(line))
                except Exception:
                    pass
        for act in acts:
            if str(act.get("status")) != "done":
                continue
            text = str(act.get("action") or "").strip()
            task = "改进经验：" + text[:180]
            if not text or task in known:
                continue
            if gm.remember(task=task,
                           answer="已完成改进动作：" + text,
                           channel="content", quality=75,
                           route="self_improve"):
                known.add(task)
                added += 1
        return {"ok": True, "added": added, "items": len(known)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def list_actions(root, limit=30):
    p = _actions_path(root)
    rows = []
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    try:
        sync_actions_to_memory(root)
    except Exception:
        pass
    return {"ok": True, "n": len(rows), "actions": rows[-max(1, int(limit or 30)):]}


def resolve_action(root, action_id, status="done"):
    p = _actions_path(root)
    rows = []
    hit = None
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
            except Exception:
                continue
            if str(row.get("id")) == str(action_id):
                row["status"] = str(status or "done")
                row["resolved_at"] = time.time()
                hit = row
            rows.append(row)
    if hit:
        p.write_text("".join(json.dumps(x, ensure_ascii=False) + chr(10)
                             for x in rows), encoding="utf-8")
    return {"ok": bool(hit), "action": hit}


def ensure_actions(root):
    existing = list_actions(root, 500).get("actions") or []
    seen = {str(x.get("proposal_id")) for x in existing}
    added = 0
    for prop in list_proposals(root, 200).get("proposals") or []:
        pid = str(prop.get("id"))
        if pid in seen:
            continue
        acts = _extract_actions(prop.get("content"))
        if not acts:
            continue
        with open(_actions_path(root), "a", encoding="utf-8") as fh:
            for i, act in enumerate(acts):
                fh.write(json.dumps({
                    "id": pid + "-a" + str(i + 1),
                    "proposal_id": pid,
                    "signature": prop.get("signature"),
                    "action": act, "status": "open",
                    "at": time.time()}, ensure_ascii=False) + chr(10))
        added += len(acts)
    return {"ok": True, "added": added, "n": len(existing) + added}


def list_proposals(root, limit=50):
    try:
        backfill_signatures(root)
        dedupe_history(root)
    except Exception:
        pass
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
            ensure_actions(root)
        except Exception:
            pass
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