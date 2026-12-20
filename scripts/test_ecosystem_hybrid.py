# -*- coding: utf-8 -*-
"""生态图判据：hybrid 退役节点不计分、DSH 用持久化地址。"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import ecosystem as eco  # noqa: E402

checks = []


def ck(name, cond, detail=""):
    checks.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + ((" :: " + str(detail)) if not cond else ""))


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "dgtf_memory" / "agent_traces").mkdir(parents=True)
        (root / "dgtf_memory" / "learning").mkdir(parents=True)
        (root / "dgtf_memory" / "autonomy").mkdir(parents=True)
        (root / "docs" / "reports").mkdir(parents=True)
        (root / "projects" / "p1" / "docs").mkdir(parents=True)
        (root / "deliveries").mkdir()
        (root / "dgtf_memory" / "dsh_web_url.txt").write_text(
            "http://127.0.0.1:55400\n", encoding="utf-8")
        (root / "dgtf_memory" / "agent_memory").mkdir(parents=True)
        (root / "dgtf_memory" / "agent_memory" / "notes.jsonl").write_text(
            "{}\n", encoding="utf-8")
        (root / "dgtf_memory" / "agent_traces" / "events.jsonl").write_text(
            "{}\n", encoding="utf-8")
        (root / "dgtf_memory" / "learning" / "research_notes.jsonl").write_text(
            "{}\n", encoding="utf-8")
        (root / "projects" / "p1" / "docs" / "TECH_RADAR.json").write_text(
            "{}", encoding="utf-8")
        (root / "docs" / "reports" / "tech_research_x.json").write_text(
            "{}", encoding="utf-8")
        (root / "dgtf_memory" / "autonomy" / "guard.json").write_text(
            json.dumps({"project_ok": True, "project_anomalies": []}),
            encoding="utf-8")
        (root / "dgtf_config.yaml").write_text(
            "api:\n  base_url: http://127.0.0.1:8080/v1\n", encoding="utf-8")

        seen = []

        def fake_get(url, timeout=2.0):
            seen.append(url)
            if "/api/health" in url:
                return {"ok": True, "data": {"version": "x"}}
            if "/api/sa/autonomy/status" in url:
                return {"ok": True, "data": {"pending_proposals": 0}}
            if "55400" in url:
                return {"ok": True, "data": {}}
            if "127.0.0.1:65388" in url:
                return {"ok": False, "error": "old_port_should_not_be_used"}
            if any(h in url for h in ("8080", "8081", "8771", "8774")):
                return {"ok": True, "data": {}}
            return {"ok": False, "error": "offline"}

        g = eco.build_graph(root=root, http_get=fake_get)
        nodes = {n["id"]: n for n in g["nodes"]}
        ck("dsh_uses_persisted_url", any("55400" in u for u in seen)
           and not any("65388" in u for u in seen), seen)
        ck("legacy_retired", nodes["local_llm_05"]["status"] == "retired"
           and nodes["shim"]["status"] == "retired",
           {k: nodes[k]["status"] for k in ("local_llm_05", "shim")})
        ck("legacy_not_critical", nodes["local_llm_05"]["critical"] is False)
        b = g["balance"]
        ck("balance_balanced", b["status"] == "balanced" and b["score"] >= 70,
           b)
        ck("retired_excluded", b.get("nodes_retired") == 2
           and b.get("nodes_total") == len(g["nodes"]) - 2, b)

    n_fail = sum(1 for _, ok, _ in checks if not ok)
    print("TOTAL %d PASS %d FAIL %d ecosystem_hybrid" %
          (len(checks), len(checks) - n_fail, n_fail))
    return 1 if n_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
