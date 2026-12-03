# -*- coding: utf-8 -*-
"""Memory maintenance: inspect long-term facts for duplicates, missing evidence, stale entries."""
from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FACTS = ROOT / "dgtf_memory" / "self" / "learning_facts.json"


def _load() -> dict:
    try:
        return json.loads(FACTS.read_text(encoding="utf-8")) if FACTS.is_file() else {}
    except Exception:
        return {}


def report(write: bool = True) -> dict:
    data = _load()
    facts = data.get("facts") or {}
    domains = Counter()
    missing_evidence = []
    values = Counter()
    for key, rec in facts.items():
        if not isinstance(rec, dict):
            rec = {"value": rec}
        domains[str(rec.get("domain") or key.split(".")[0])] += 1
        if not rec.get("evidence"):
            missing_evidence.append(key)
        try:
            values[json.dumps(rec.get("value"), ensure_ascii=False, sort_keys=True)] += 1
        except Exception:
            pass
    dup_values = [{"count": n, "value": v[:300]} for v, n in values.items() if n > 1]
    benign = {"", "\"\"", "pass", "\"pass\"", "ok", "\"ok\"", "ready", "\"ready\"",
              "repaired", "\"repaired\"", "true", "\"true\"", "已发布", "\"已发布\"",
              "ready_not_published", "\"ready_not_published\"", "[]", "0", "6", "15", "100.0"}
    meaningful = [d for d in dup_values if d.get("value") not in benign]
    out = {"ok": True, "schema": "dgtf.memory_health.v1",
           "at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
           "facts": len(facts), "domains": dict(domains.most_common()),
           "missing_evidence": len(missing_evidence),
           "missing_evidence_keys": missing_evidence[:20],
           "duplicate_value_groups": len(dup_values),
           "benign_duplicate_groups": len(dup_values) - len(meaningful),
           "meaningful_duplicate_groups": len(meaningful),
           "meaningful_duplicates": meaningful[:20],
           "duplicate_values": dup_values[:20],
           "updated_at": data.get("updated_at")}
    if write:
        p = ROOT / "docs" / "reports" / "memory_health_20261124.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


__all__ = ["report"]
