# -*- coding: utf-8 -*-
"""技术知识库 -> 可复评提案（agent_daemon 调用）。

只做本地追踪：
  读取 dgtf_memory/agent_knowledge.jsonl
  筛出 triage in (actionable, evaluate, observe)
  生成 dgtf_memory/dsh_proposals/prop-kn-<fingerprint>.json
不修改源码、不调用 LLM、不发网络请求。

同一知识条目的稳定键由 title/url/query 决定；条目内容或 triage 变化时，
旧 pending 提案自动 superseded，新指纹生成新提案，保证可复评且不重复。
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KNOWLEDGE = ROOT / "dgtf_memory" / "agent_knowledge.jsonl"
PROPOSAL_DIR = ROOT / "dgtf_memory" / "dsh_proposals"
TARGET_TRIAGES = ("actionable", "evaluate", "observe")
PRIORITY = {"actionable": 0, "evaluate": 1, "observe": 2}


def _rows():
    out = []
    try:
        text = KNOWLEDGE.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            rec = json.loads(ln)
        except ValueError:
            continue
        if isinstance(rec, dict) and str(rec.get("triage") or "") in TARGET_TRIAGES:
            out.append(rec)
    out.sort(key=lambda r: (PRIORITY.get(str(r.get("triage")), 9),
                            str(r.get("title") or "")))
    return out


def stable_key(row: dict) -> str:
    raw = "|".join(str(row.get(k) or "") for k in ("title", "url", "query"))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def fingerprint(row: dict) -> str:
    raw = "|".join([
        stable_key(row),
        str(row.get("triage") or ""),
        str(row.get("action") or ""),
        str(row.get("applicability") or ""),
    ])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _atomic_json(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp",
                               dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def _plan(row: dict) -> str:
    title = str(row.get("title") or "技术知识条目")[:120]
    triage = str(row.get("triage") or "")
    return (
        "涉及文件：技术知识库及相关实现/配置（先只读复核，不直接改主链路）。\n"
        "步骤：1) 复核《%s》的适用性与时效；2) 对照当前代码/配置确认是否已落地；"
        "3) 若未落地，给出最小改动、回滚与验证命令；4) 更新知识库 triage。\n"
        "风险：知识可能过时或来源不足；不得绕过安全边界；高风险改动留人工。\n"
        "验证：运行 fast_gate、相关测试与针对性验收；记录证据链接。\n"
        "当前 triage：%s；来源：%s"
    ) % (title, triage, str(row.get("url") or "")[:300])


def _proposal(row: dict) -> dict:
    title = str(row.get("title") or "技术知识待复评")[:160]
    triage = str(row.get("triage") or "observe")
    fp = fingerprint(row)
    pid = "prop-kn-" + fp[:16]
    claim = str(row.get("claim") or row.get("content") or "").strip()
    detail = claim[:1400] or ("来源：%s" % row.get("url", ""))
    return {
        "id": pid,
        "ts": time.time(),
        "task": {
            "title": "技术知识待复评：" + title,
            "detail": detail,
            "kind": "knowledge_eval",
            "severity": "med" if triage in ("actionable", "evaluate") else "low",
        },
        "plan": _plan(row),
        "status": "pending",
        "origin": "agent_daemon_knowledge",
        "source": "agent_knowledge",
        "knowledge_key": stable_key(row),
        "knowledge_fingerprint": fp,
        "knowledge_triage": triage,
        "knowledge_url": str(row.get("url") or ""),
        "knowledge_query": str(row.get("query") or ""),
        "triage": {
            "category": "probe_quality",
            "priority": "P2",
            "auto_decision": "manual",
            "auto_reason": "knowledge_reassess",
        },
        "reassessments": [],
    }


def _scan_existing():
    out = {}
    if not PROPOSAL_DIR.is_dir():
        return out
    for p in PROPOSAL_DIR.glob("prop-kn-*.json"):
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        key = str(rec.get("knowledge_key") or "")
        if key:
            out.setdefault(key, []).append((p, rec))
    return out


def sync(limit: int = 5) -> dict:
    """最多新增 limit 条；每轮调用即可持续追踪。"""
    try:
        limit = max(0, int(limit))
    except (TypeError, ValueError):
        limit = 5
    existing = _scan_existing()
    created = skipped = superseded = 0
    made = []
    for row in _rows():
        key = stable_key(row)
        fp = fingerprint(row)
        pid = "prop-kn-" + fp[:16]
        path = PROPOSAL_DIR / (pid + ".json")
        active = [x for x in existing.get(key, [])
                  if str(x[1].get("status")) in ("pending", "confirmed")]
        same_active = next((x for x in active
                            if str(x[1].get("knowledge_fingerprint")) == fp), None)
        if same_active is not None:
            skipped += 1
            continue
        if path.exists():
            skipped += 1
            continue
        if created >= limit:
            break
        for p, rec in active:
            rec = dict(rec)
            rec["status"] = "superseded"
            rec["superseded_at"] = time.time()
            rec["resolution_reason"] = "知识条目已更新，由新指纹提案接替"
            _atomic_json(p, rec)
            superseded += 1
        rec = _proposal(row)
        _atomic_json(path, rec)
        made.append({"id": pid, "triage": rec["knowledge_triage"],
                     "title": rec["task"]["title"]})
        created += 1
    return {"ok": True, "target": len(_rows()), "created": created,
            "skipped": skipped, "superseded": superseded,
            "proposals": made, "ts": time.time()}


if __name__ == "__main__":
    print(json.dumps(sync(), ensure_ascii=False, indent=1))
