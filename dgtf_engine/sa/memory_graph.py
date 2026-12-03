# -*- coding: utf-8 -*-
"""Build a compact memory graph from long-term facts and evidence paths."""
from __future__ import annotations

import json
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FACTS = ROOT / "dgtf_memory" / "self" / "learning_facts.json"
OUT = ROOT / "dgtf_memory" / "self" / "memory_graph.json"


def build(write: bool = True) -> dict:
    try:
        data = json.loads(FACTS.read_text(encoding="utf-8")) if FACTS.is_file() else {}
    except Exception:
        data = {}
    facts = data.get("facts") or {}
    domains = Counter()
    evidence = defaultdict(list)
    nodes = []
    edges = []
    for key, rec in facts.items():
        if not isinstance(rec, dict):
            rec = {"value": rec}
        dom = str(rec.get("domain") or key.split(".")[0])
        domains[dom] += 1
        nodes.append({"id": key, "type": "fact", "domain": dom})
        edges.append({"from": "domain:" + dom, "to": key, "rel": "contains"})
        for ev in rec.get("evidence") or []:
            ev = str(ev)
            evidence[ev].append(key)
            edges.append({"from": key, "to": "evidence:" + ev, "rel": "evidence"})
    for dom, n in domains.items():
        nodes.append({"id": "domain:" + dom, "type": "domain", "count": n})
    for ev, keys in evidence.items():
        nodes.append({"id": "evidence:" + ev, "type": "evidence", "count": len(keys)})
    out = {"ok": True, "schema": "dgtf.memory_graph.v1",
           "at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
           "facts": len(facts), "domains": dict(domains),
           "evidence_files": len(evidence),
           "nodes": nodes, "edges": edges,
           "top_domains": domains.most_common(10)}
    if write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": True, "facts": len(facts), "domains": dict(domains),
            "evidence_files": len(evidence), "top_domains": domains.most_common(10),
            "nodes": len(nodes), "edges": len(edges), "path": str(OUT)}


__all__ = ["build"]
