# -*- coding: utf-8 -*-
"""Meta-DGTF ecosystem graph: link local services, memory, autonomy, delivery."""
from __future__ import annotations
import json
import os
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _json_get(url: str, timeout: float = 2.0):
    try:
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        ctx = ssl._create_unverified_context() if url.startswith("https") else None
        req = urllib.request.Request(url, headers={"User-Agent": "dgtf-ecosystem"})
        with op.open(req, timeout=timeout) as r:
            return {"ok": 200 <= r.status < 400,
                    "data": json.loads(r.read().decode("utf-8", "replace"))}
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:120])}


def _token(root: Path):
    try:
        return (root / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def _dsh_url(root: Path) -> str:
    """优先读 App 持久化的 DSH 地址，不再写死旧端口 65388。"""
    try:
        p = root / "dgtf_memory" / "dsh_web_url.txt"
        if p.is_file():
            u = p.read_text(encoding="utf-8", errors="replace").strip().rstrip("/")
            if u.startswith("http"):
                return u + "/"
    except Exception:
        pass
    return "http://127.0.0.1:65388/"


def _hybrid_mode(root: Path) -> bool:
    """当前是否 hybrid 部署（legacy 0.5B 8772/8773 已退役）。"""
    try:
        from dgtf_app import hybrid_chain as _hc
        if str(_hc.mode()) == "hybrid":
            return True
    except Exception:
        pass
    try:
        import yaml as _yaml
        cfg = _yaml.safe_load((root / "dgtf_config.yaml").read_text(
            encoding="utf-8", errors="replace")) or {}
        base = str(((cfg.get("api") or {}).get("base_url")) or "")
        return ":8080" in base or ":8081" in base
    except Exception:
        return False


def build_graph(root: Path | None = None, http_get=None):
    root = Path(root or ROOT)
    get = http_get or _json_get
    token = _token(root)
    base = "https://127.0.0.1:8765"
    nodes = []

    def add(node_id, label, status, detail="", critical=False):
        nodes.append({"id": node_id, "label": label, "status": status,
                      "detail": detail, "critical": bool(critical)})

    h = get(base + "/api/health?full=1&t=" + token)
    app_ok = h.get("ok")
    add("app", "Meta-DGTF App", "ok" if app_ok else "off",
        (h.get("data") or {}).get("version", "") if app_ok else h.get("error", ""), True)

    pending = None
    if app_ok:
        a = get(base + "/api/sa/autonomy/status?t=" + token)
        if a.get("ok"):
            pending = (a.get("data") or {}).get("pending_proposals")
    add("autonomy", "Autonomy", "ok" if pending in (0, None) else "degraded",
        {"pending": pending}, True)

    guard = {}
    try:
        guard = json.loads((root / "dgtf_memory" / "autonomy" / "guard.json").read_text(encoding="utf-8"))
    except Exception:
        pass
    _maint = {}
    try:
        _mp = root / "dgtf_memory" / "autonomy" / "maintenance.json"
        if _mp.is_file():
            _maint = json.loads(_mp.read_text(encoding="utf-8"))
    except Exception:
        _maint = {}
    _now_ts = time.time()
    _maint_active = bool(_maint.get("active")) and \
        float(_maint.get("start_ts") or 0) <= _now_ts <= float(_maint.get("end_ts") or 0)
    _exempt = {"app_restart_hot", "app_flapping", "external_automation_action"}
    _anoms = list(guard.get("project_anomalies") or [])
    _effective_anoms = [a for a in _anoms if not (_maint_active and a in _exempt)]
    gok = (bool(guard.get("project_ok")) or (_maint_active and not _effective_anoms)) and not _effective_anoms
    add("guard", "Guard", "ok" if gok else "degraded",
        {"project_ok": guard.get("project_ok"),
         "anomalies": _anoms,
         "maintenance_active": _maint_active})

    # ★ 2026-12-20（App 2.16.651）：hybrid 模式下 legacy 0.5B(8772)/shim(8773)
    #   已退役，不应再作为 off 节点拖低生态分或让 critical_ok 恒假；
    #   DSH 端口改读持久化 dsh_web_url.txt（原写死 65388 早已失效）。
    _hm = _hybrid_mode(root)
    for key, label, url, critical in (
        ("local_llm_05", "Qwen2.5-0.5B + LoRA", "http://127.0.0.1:8772/health", True),
        ("shim", "OpenAI shim 8773", "http://127.0.0.1:8773/v1/models", False),
        ("llama35b", "Qwen3.6-35B-A3B", "http://127.0.0.1:8080/v1/models", False),
        ("model4b", "Qwen3-4B proxy", "http://127.0.0.1:8081/v1/models", False),
        ("bge", "BGE embedding", "http://127.0.0.1:8771/health", False),
        ("lodedb", "LoDeDB", "http://127.0.0.1:8774/health", False),
        ("dsh", "DSH / MCP runtime", _dsh_url(root), False),
    ):
        if _hm and key in ("local_llm_05", "shim"):
            add(key, label, "retired",
                "legacy 0.5B/shim retired (hybrid mode)", False)
            continue
        r = get(url)
        add(key, label, "ok" if r.get("ok") else "off", r.get("error", ""), critical)

    mem = root / "dgtf_memory"
    mem_files = [mem / "agent_memory" / "notes.jsonl",
                 mem / "facts.json", mem / "self" / "facts.json"]
    facts = next((x for x in mem_files if x.is_file()), None)
    add("memory", "Long-term memory",
        "ok" if facts is not None else "degraded",
        {"facts_bytes": facts.stat().st_size if facts is not None else 0}, True)

    deliveries = list((root / "deliveries").glob("*")) if (root / "deliveries").is_dir() else []
    add("delivery", "Delivery loop", "ok" if (root / "deliveries").is_dir() else "off",
        {"packages": len(deliveries)})

    radars = list((root / "projects").glob("*/docs/TECH_RADAR.json")) if (root / "projects").is_dir() else []
    add("tech_radar", "Tech radar", "ok" if radars else "degraded",
        {"radars": len(radars)})

    reports = list((root / "docs" / "reports").glob("tech_research_*.json")) if (root / "docs" / "reports").is_dir() else []
    add("research", "Research memory", "ok" if reports else "degraded",
        {"reports": len(reports)})
    traces = []
    try:
        tp = root / "dgtf_memory" / "agent_traces" / "events.jsonl"
        traces = [x for x in tp.read_text(encoding="utf-8").splitlines() if x.strip()]
    except Exception:
        pass
    add("traces", "Agent traces", "ok" if traces else "degraded",
        {"events": len(traces)})
    notes = []
    try:
        np = root / "dgtf_memory" / "learning" / "research_notes.jsonl"
        notes = [x for x in np.read_text(encoding="utf-8").splitlines() if x.strip()]
    except Exception:
        pass
    add("research_notes", "Research memory notes", "ok" if notes else "degraded",
        {"notes": len(notes)})

    edges = [
        {"from": "app", "to": "autonomy", "kind": "executes"},
        {"from": "autonomy", "to": "guard", "kind": "guarded_by"},
        {"from": "autonomy", "to": "local_llm_05", "kind": "local_inference"},
        {"from": "app", "to": "shim", "kind": "openai_compat"},
        {"from": "shim", "to": "local_llm_05", "kind": "upstream"},
        {"from": "autonomy", "to": "llama35b", "kind": "hybrid"},
        {"from": "autonomy", "to": "model4b", "kind": "hybrid"},
        {"from": "shim", "to": "bge", "kind": "retrieval"},
        {"from": "autonomy", "to": "memory", "kind": "context"},
        {"from": "memory", "to": "research", "kind": "evidence"},
        {"from": "delivery", "to": "tech_radar", "kind": "informed_by"},
        {"from": "tech_radar", "to": "research", "kind": "backed_by"},
        {"from": "guard", "to": "delivery", "kind": "quality_gate"},
        {"from": "app", "to": "dsh", "kind": "mcp_dsh_runtime"},
    ]
    scored = [n for n in nodes if n["status"] != "retired"]
    ok = sum(1 for n in scored if n["status"] == "ok")
    critical = [n for n in scored if n["critical"]]
    crit_ok = all(n["status"] == "ok" for n in critical)
    score = round(100.0 * ok / max(1, len(scored)))
    if not crit_ok:
        score = min(score, 60)
    if pending not in (0, None):
        score = min(score, 55)
    if not gok:
        score = min(score, 65)
    balance = {
        "score": score,
        "status": "balanced" if score >= 70 and crit_ok else "degraded",
        "nodes_ok": ok, "nodes_total": len(scored),
        "nodes_retired": len(nodes) - len(scored),
        "critical_ok": crit_ok, "pending": pending,
        "guard_ok": gok,
        "anomalies": _anoms,
        "maintenance_active": _maint_active,
    }
    graph = {"schema": "dgtf.ecosystem_graph.v1",
             "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
             "balance": balance, "nodes": nodes, "edges": edges}
    out = root / "docs"
    out.mkdir(parents=True, exist_ok=True)
    (out / "ECOSYSTEM_GRAPH.json").write_text(
        json.dumps(graph, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    md = ["# 生态链路图", "", "生成：" + graph["generated_at"], "",
          "- 平衡分：%d/100（%s）" % (score, balance["status"]),
          "- 节点：%d/%d ok（retired %d）" % (ok, len(scored),
                                          len(nodes) - len(scored)),
          "- pending：%s" % pending, "",
          "| 节点 | 状态 | 详情 |", "|---|---|---|"]
    for n in nodes:
        md.append("| %s | %s | %s |" % (n["id"], n["status"],
                                        str(n["detail"])[:100]))
    md += ["", "## 链路", ""]
    for e in edges:
        md.append("- %s → %s（%s）" % (e["from"], e["to"], e["kind"]))
    (out / "ECOSYSTEM_GRAPH.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return graph


def brief(root: Path | None = None) -> str:
    root = Path(root or ROOT)
    try:
        g = json.loads((root / "docs" / "ECOSYSTEM_GRAPH.json").read_text(encoding="utf-8"))
    except Exception:
        return ""
    b = g.get("balance") or {}
    lessons = []
    try:
        lp = root / "dgtf_memory" / "learning" / "lessons.jsonl"
        lessons = [json.loads(x) for x in lp.read_text(encoding="utf-8").splitlines()[-3:] if x.strip()]
    except Exception:
        pass
    tail = ""
    if lessons:
        tail += "；最近交付：" + ", ".join(
            "%s:%s" % (x.get("product"), "PASS" if x.get("ok") else "FAIL")
            for x in lessons)
    research = []
    try:
        rp = root / "dgtf_memory" / "learning" / "research_notes.jsonl"
        research = [json.loads(x) for x in rp.read_text(encoding="utf-8").splitlines()[-2:] if x.strip()]
    except Exception:
        pass
    if research:
        tail += "；最近研究：" + ", ".join(
            str(x.get("question") or "")[:40] for x in research)
    return ("生态平衡 %s/100（%s），节点 %s/%s，pending=%s，anomalies=%s" % (
        b.get("score"), b.get("status"), b.get("nodes_ok"),
        b.get("nodes_total"), b.get("pending"), b.get("anomalies")) + tail)