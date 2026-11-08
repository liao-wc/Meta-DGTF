# -*- coding: utf-8 -*-
"""历史签署记录只读注解：不改签名、不改账本、不伪造字段。"""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SIGNED = ROOT / "docs" / "human_signoff_signed"
OUT = ROOT / "docs" / "human_signoff_historical_annotations.json"
FIELDS = ("answer_hierarchy", "answer_source", "answer_status", "answer_quality",
          "answer_contract", "route", "solve_decision", "artifact_trace")
SPECIAL = {
    "20261108_090306": "签署时旧版答案提取缺陷导致 answer_excerpt 为空；签名记录不可改写，仅作历史注解。",
    "20261108_085323": "历史总验证记录缺少 self_eval；不改写历史产物。",
    "20261108_085438": "历史总验证记录缺少 self_eval；不改写历史产物。",
}


def build() -> dict:
    rows = []
    if SIGNED.is_dir():
        for f in sorted(SIGNED.glob("*.json")):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            rid = str(d.get("run_id") or f.stem)
            missing = [k for k in FIELDS if not d.get(k)]
            empty_excerpt = not str(d.get("answer_excerpt") or "").strip()
            if not missing and not empty_excerpt:
                continue
            notes = []
            if missing:
                notes.append("历史记录缺少字段：" + "、".join(missing) + "；只读注解，不改写签名。")
            if empty_excerpt:
                notes.append("answer_excerpt 为空；签名记录不可改写。")
            if rid in SPECIAL:
                notes.append(SPECIAL[rid])
            rows.append({
                "run_id": rid,
                "signed_at": d.get("signed_at") or "",
                "label": d.get("label") or "",
                "reviewer": d.get("reviewer") or "",
                "missing_fields": missing,
                "empty_answer_excerpt": empty_excerpt,
                "immutable": True,
                "note": " ".join(notes),
            })
    out = {
        "schema": "dgtf.human_signoff_historical_annotations.v1",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "note": "只读注解；不得修改已签署记录/账本/签名。",
        "special_records": {k: v for k, v in SPECIAL.items()},
        "records": rows,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = build()
    print(json.dumps({"ok": True, "records": len(o["records"]),
                      "path": str(OUT)}, ensure_ascii=False))
