# -*- coding: utf-8 -*-
"""按原因逐类复核 answer_ready=false；只读分类，不改 quality。"""
from __future__ import annotations
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
REPORT = ROOT / "docs" / "answer_ready_false_review_latest.json"


def category(reason: str):
    r = str(reason or "").lower()
    if not r.strip() or "无原因" in r:
        return "no_reason"
    if "答案为空" in r or "答案未针对" in r:
        return "empty_answer"
    if "契约缺失" in r or "contract" in r:
        return "contract_missing"
    if "过程合同" in r or "过程合同=未通过" in r:
        return "process_unverified"
    if "事实未" in r or "四层不齐" in r or "证据" in r:
        return "evidence_layers"
    if "外部验证" in r:
        return "external_unverified"
    if "体力" in r or "预算" in r:
        return "budget_truncated"
    if "子问题清单" in r or "关系综合答案" in r:
        return "answer_shape"
    if "一致性" in r:
        return "consistency"
    return "other"


ACTION = {
    "empty_answer": "复核答案生成；若仍为空，重新生成或标 unsolved",
    "contract_missing": "重新生成时补契约，或保留 unverified",
    "process_unverified": "保留 unverified；过程合同需单独改进",
    "evidence_layers": "补证据/补层，不改状态",
    "no_reason": "人工补原因",
    "external_unverified": "外部验证/人类签署决定；不批量改状态",
    "budget_truncated": "预算决策；可重跑或接受截断",
    "answer_shape": "答案形态复核；必要时重跑",
    "consistency": "跨视角一致性复核；必要时重跑",
    "other": "人工逐条复核",
}


def build() -> dict:
    rows = []
    seen = set()
    archive = OUT / "_archive_duplicates"
    files = sorted(OUT.glob("*.packed.json")) + sorted(archive.glob("*.packed.json"))
    archive_names = {x.name for x in archive.glob("*.packed.json")}
    for p in files:
        archived = p.parent == archive
        if not archived and p.name in archive_names:
            continue  # 测试 fixture 的只读恢复副本，不重复计入历史复核
        try:
            d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        except Exception:  # noqa: BLE001
            continue
        q = d.get("quality") or {}
        if q.get("answer_ready") is not False:
            continue
        key = str(d.get("id") or p.stem)
        duplicate_copy = key in seen
        seen.add(key)
        reason = str(q.get("answer_ready_reason") or "")
        cat = category(reason)
        rows.append({"run_id": str(d.get("id") or p.name),
                     "file": p.name,
                     "archived": archived,
                     "duplicate_copy": duplicate_copy,
                     "question": str(d.get("question") or ""),
                     "answer_ready_reason": reason[:300],
                     "category": cat,
                     "action": ACTION.get(cat, ACTION["other"]),
                     "status_kept": "unverified",
                     "rewritten": False})
    by = Counter(x["category"] for x in rows)
    decisions = Counter(x["action"] for x in rows)
    out = {"schema": "dgtf.answer_ready_false_review.v1",
           "generated_at": datetime.now().isoformat(timespec="seconds"),
           "note": "只读复核；不批量把 unverified 改成 verified。包含重复 fixture 副本。",
           "total": len(rows),
           "unique_records": len(seen),
           "duplicate_copies": sum(1 for x in rows if x.get("duplicate_copy")),
           "categories": [{"category": k, "n": v,
                           "action": ACTION.get(k, ACTION["other"])}
                          for k, v in by.most_common()],
           "decisions": dict(decisions),
           "records": rows}
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = build()
    print(json.dumps({"ok": True, "total": o["total"],
                      "categories": o["categories"],
                      "report": str(REPORT)}, ensure_ascii=False))
