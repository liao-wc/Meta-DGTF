# -*- coding: utf-8 -*-
"""外部基准适配器：校验外部标签文件，不伪造缺失标签。"""
from __future__ import annotations
import json
from pathlib import Path

LABELS = ("solved", "partial", "unsolved")


def validate_records(records, schema_path=None) -> dict:
    rows = records if isinstance(records, list) else []
    schema = {}
    if schema_path and Path(schema_path).is_file():
        schema = json.loads(Path(schema_path).read_text(encoding="utf-8"))
    errors = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            errors.append({"row": i, "error": "not_object"}); continue
        if not str(r.get("question") or "").strip():
            errors.append({"row": i, "error": "missing_question"})
        labs = [r.get(k) for k in ("fused_label", "heuristic_label", "verdict")]
        labs = [x for x in labs if x is not None]
        if not labs:
            errors.append({"row": i, "error": "missing_label"})
        for x in labs:
            if str(x) not in LABELS:
                errors.append({"row": i, "error": "bad_label:" + str(x)})
        if not str(r.get("source") or "").strip():
            errors.append({"row": i, "error": "missing_source"})
    return {"schema": "dgtf.external_benchmark_validation.v1",
            "n": len(rows), "valid": not errors,
            "errors": errors[:20],
            "status": "ready" if rows and not errors else ("awaiting_records" if not rows else "invalid"),
            "schema_ref": str(schema_path or "")}
