#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Production SLO snapshot: gates, app health, recent run cost/quality."""
import json
import ssl
import statistics
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
OUT_MD = DOCS / "production_slo_latest.md"
OUT_JSON = DOCS / "production_slo_latest.json"


def _j(name):
    try:
        return json.loads((DOCS / name).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _ping():
    try:
        tok = (ROOT / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen(
                "https://127.0.0.1:8765/api/ping?t=" + tok,
                context=ctx, timeout=15) as resp:
            d = json.loads(resp.read().decode("utf-8"))
        return {"ok": bool(d.get("ok")),
                "version": str((d.get("app") or {}).get("version") or "")}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:160]}


def _recent_runs(n=30):
    rows = []
    packs = sorted((ROOT / "outputs").glob("run_*.packed.json"),
                   key=lambda p: p.stat().st_mtime, reverse=True)[:n]
    for p in packs:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        q = d.get("quality") or {}
        au = d.get("api_usage") or {}
        rows.append({
            "file": p.name,
            "wall_s": d.get("wall_s") or d.get("wall"),
            "tokens": d.get("llm_tokens"),
            "calls": d.get("llm_calls"),
            "quality": q.get("answer_quality"),
            "ready": q.get("answer_ready"),
            "search": au.get("search_calls"),
            "fetch": au.get("fetch_calls"),
        })
    return rows


def _num(v):
    try:
        return float(v)
    except Exception:
        return None


def main():
    cycle = _j("acceptance_cycle_latest.json")
    shard = _j("acceptance_shards/latest.json")
    full = _j("acceptance_full34_latest.json")
    app = _j("app_audit_latest.json")
    system = _j("system_audit_latest.json")
    ping = _ping()
    runs = _recent_runs()
    toks = [x["tokens"] for x in runs if _num(x.get("tokens"))]
    walls = [x["wall_s"] for x in runs if _num(x.get("wall_s"))]
    costs = []
    for p in sorted((ROOT / "outputs").glob("*.packed.json"),
                    key=lambda x: x.stat().st_mtime, reverse=True)[:30]:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        u = d.get("usage") or {}
        if _num(u.get("cost_usd")) is not None:
            costs.append(float(u["cost_usd"]))
    doc = {
        "schema": "dgtf.production_slo.v1",
        "ts": time.time(),
        "app_ping": ping,
        "gates": {
            "fast_gate": {k: cycle.get("fast_gate_summary", {}).get(k)
                          for k in ("ok", "passed", "total")},
            "silent14": {k: shard.get(k) for k in ("ok", "passed", "total", "stamp")},
            "full34": {k: full.get(k) for k in ("ok", "passed", "total")},
            "app_full_check": {"ok": app.get("ok"), "fails": app.get("fails")},
            "system_check": {"ok": system.get("ok"), "fails": system.get("fails"),
                             "warnings": system.get("warnings")},
        },
        "recent_runs": {
            "n": len(runs),
            "tokens_median": round(statistics.median(toks), 1) if toks else None,
            "wall_s_median": round(statistics.median(walls), 1) if walls else None,
            "cost_usd_median": round(statistics.median(costs), 6) if costs else None,
            "quality_counts": {},
        },
        "free_gb": system.get("free_gb"),
    }
    try:
        _hc = json.loads((ROOT / "dgtf_memory" /
                          "human_confirmations.json").read_text(
                              encoding="utf-8"))
        _items = _hc.get("items") or {}
        _done = sum(1 for v in _items.values()
                    if isinstance(v, dict) and v.get("done"))
        _pending = [str((v or {}).get("label") or k)
                    for k, v in _items.items()
                    if not (isinstance(v, dict) and v.get("done"))]
        doc["human_confirmations"] = {"done": _done,
                                      "total": len(_items),
                                      "pending": _pending}
    except Exception:
        doc["human_confirmations"] = {"done": 0, "total": 6,
                                      "pending": ["human_confirmations_unreadable"]}
    counts = {}
    anatomy = {"answer_present": 0, "official_evidence": 0,
               "gates_relevance_ok": 0, "quality_verified": 0,
               "evidence_but_unverified": 0}
    for r in runs:
        counts[str(r.get("quality"))] = counts.get(str(r.get("quality")), 0) + 1
    for p in sorted((ROOT / "outputs").glob("run_*.packed.json"),
                    key=lambda x: x.stat().st_mtime, reverse=True)[:30]:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        q = d.get("quality") or {}
        s = q.get("answer_summary") or {}
        gates = q.get("answer_gates") or {}
        ans = bool(str(s.get("answer") or "").strip())
        off = bool(s.get("official_evidence_ids") or [])
        rel_ok = (gates.get("relevance") or {}).get("verdict") == "ok"
        verified = q.get("answer_quality") == "verified"
        if ans:
            anatomy["answer_present"] += 1
        if off:
            anatomy["official_evidence"] += 1
        if rel_ok:
            anatomy["gates_relevance_ok"] += 1
        if verified:
            anatomy["quality_verified"] += 1
        elif ans and rel_ok:
            anatomy["evidence_but_unverified"] += 1
    doc["recent_runs"]["quality_counts"] = counts
    doc["recent_runs"]["quality_anatomy"] = anatomy
    OUT_JSON.write_text(json.dumps(doc, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    lines = ["# Meta-DGTF 生产 SLO 快照", "",
             "- 生成时间: " + time.strftime("%Y-%m-%d %H:%M:%S"),
             "- App: " + str(ping.get("version")) + " / ping=" + str(ping.get("ok")),
             "", "## 门禁", ""]
    g = doc["gates"]
    lines.append("- FAST GATE: %s/%s ok=%s" % (
        g["fast_gate"].get("passed"), g["fast_gate"].get("total"),
        g["fast_gate"].get("ok")))
    lines.append("- silent14: %s/%s ok=%s (%s)" % (
        g["silent14"].get("passed"), g["silent14"].get("total"),
        g["silent14"].get("ok"), g["silent14"].get("stamp")))
    lines.append("- full34: %s/%s ok=%s" % (
        g["full34"].get("passed"), g["full34"].get("total"),
        g["full34"].get("ok")))
    lines.append("- app_full_check: ok=%s fails=%s" % (
        g["app_full_check"].get("ok"), g["app_full_check"].get("fails")))
    lines.append("- system_check: ok=%s fails=%s" % (
        g["system_check"].get("ok"), g["system_check"].get("fails")))
    _hc = doc.get("human_confirmations") or {}
    lines += ["", "## 人工确认", "",
              "- 已确认: %s/%s" % (_hc.get("done"), _hc.get("total")),
              "- 待确认: " + ("; ".join(_hc.get("pending") or [])
                              or "无")]
    r = doc["recent_runs"]
    lines += ["", "## 最近真跑（%d）" % r["n"], "",
              "- tokens 中位: " + str(r["tokens_median"]),
              "- wall_s 中位: " + str(r["wall_s_median"]),
              "- cost_usd 中位: " + str(r["cost_usd_median"]),
              "- quality 分布: " + json.dumps(r["quality_counts"], ensure_ascii=False),
              "- quality 解剖: " + json.dumps(r.get("quality_anatomy") or {}, ensure_ascii=False),
              "", "## 运行资源", "",
              "- D 盘可用: " + str(doc["free_gb"]) + " GB"]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        hist = DOCS / "production_slo_history.jsonl"
        with hist.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({
                "ts": doc["ts"], "app": ping.get("version"),
                "fast": g["fast_gate"].get("ok"),
                "silent14": g["silent14"].get("ok"),
                "full34": g["full34"].get("ok"),
                "tokens_median": r["tokens_median"],
                "cost_usd_median": r["cost_usd_median"],
                "quality": r["quality_counts"],
                "human_confirmations": doc.get("human_confirmations")},
               ensure_ascii=False) + "\n")
    except Exception:
        pass
    print(json.dumps({"app": ping, "gates": {k: v.get("ok") if isinstance(v, dict) else None
                                             for k, v in g.items()},
                      "tokens_median": r["tokens_median"],
                      "cost_usd_median": r["cost_usd_median"]},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
