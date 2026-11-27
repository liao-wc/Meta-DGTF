# -*- coding: utf-8 -*-
"""错误/纠正经验捕获（只产候选，不改答案、不绕签核）。

来源：本机技能 self-improving-agent。复用现有
dgtf_memory/self_improvement_proposals.jsonl 与 proposals.py 的字段契约，
写入 status=open / source_assessment=error-correction 的候选提案。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def path() -> Path:
    override = os.environ.get("DGTF_PROPOSALS_PATH")
    if override:
        return Path(override)
    return ROOT / "dgtf_memory" / "self_improvement_proposals.jsonl"


def _sig(error: str, correction: str) -> str:
    text = re.sub(r"\d+", "N", (error + "|" + correction).lower())
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def _load() -> list:
    p = path()
    rows = []
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


def capture(session_id: str, task: str, error: str, correction: str,
            source: str = "error-correction") -> dict:
    """写一条开放候选；重复签名在 7 天内只记 duplicate_count。"""
    err = str(error or "").strip()
    cor = str(correction or "").strip()
    if not err or not cor:
        return {"ok": False, "error": "error_and_correction_required"}
    rows = _load()
    sig = _sig(err, cor)
    now = time.time()
    for row in rows:
        if (str(row.get("signature") or "") == sig
                and str(row.get("status")) in ("open", "resolved")
                and now - float(row.get("at") or 0) < 7 * 86400):
            row["duplicate_count"] = int(row.get("duplicate_count") or 0) + 1
            row["last_duplicate_at"] = now
            p = path()
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".tmp")
            tmp.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n"
                                   for x in rows), encoding="utf-8")
            tmp.replace(p)
            return {"ok": True, "id": row.get("id"), "deduplicated": True}
    rec = {
        "id": "prop-ec-" + hashlib.sha1(
            (sig + str(session_id or "")).encode("utf-8")).hexdigest()[:10],
        "session_id": str(session_id or ""),
        "task": str(task or "")[:2000],
        "at": now,
        "status": "open",
        "signature": sig,
        "source_assessment": str(source or "error-correction"),
        "content": "错误：" + err[:2000] + "\n纠正：" + cor[:4000],
        "writes_answer": False,
        "writes_memory": False,
        "requires_signoff": True,
    }
    p = path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return {"ok": True, "id": rec["id"], "deduplicated": False}


def recent(limit: int = 20) -> dict:
    rows = _load()
    return {"ok": True, "n": len(rows),
            "items": rows[-max(1, int(limit or 20)):]}


def status() -> dict:
    rows = _load()
    ec = [r for r in rows if str(r.get("source_assessment") or "") == "error-correction"]
    return {"ok": True, "path": str(path()), "total": len(rows),
            "error_correction": len(ec), "open": sum(
                1 for r in ec if str(r.get("status")) == "open")}
