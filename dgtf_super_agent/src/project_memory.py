# -*- coding: utf-8 -*-
"""Cross-project memory and proactive inspection for the SA ecosystem."""
from __future__ import annotations
import json
import time
from pathlib import Path


def _read(p, n=4000):
    try:
        return Path(p).read_text(encoding="utf-8", errors="replace")[:n]
    except Exception:
        return ""


def _json(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default if default is not None else {}


def _gate_states(root):
    out = {}
    gdir = Path(root) / "dgtf_memory" / "product_gates"
    try:
        for p in gdir.glob("*.json"):
            g = _json(p)
            prod = str(g.get("product") or "")
            if not prod:
                continue
            out.setdefault(prod, []).append({
                "gate": g.get("gate_id"), "kind": g.get("kind"),
                "status": g.get("status"), "signed_by": g.get("signed_by")})
    except Exception:
        pass
    return out


def _lessons(root):
    rows = []
    try:
        p = Path(root) / "dgtf_memory" / "learning" / "lessons.jsonl"
        for ln in p.read_text(encoding="utf-8").splitlines()[-600:]:
            try:
                rows.append(json.loads(ln))
            except Exception:
                pass
    except Exception:
        pass
    return rows


def index_projects(root):
    root = Path(root)
    projects = []
    gates = _gate_states(root)
    lessons = _lessons(root)
    pdir = root / "projects"
    try:
        dirs = sorted([p for p in pdir.iterdir() if p.is_dir()])
    except Exception:
        dirs = []
    for p in dirs:
        tasks = _json(p / "docs" / "TASKS.json", {})
        tl = tasks.get("tasks") or []
        counts = {}
        for t in tl:
            k = str(t.get("status") or "unknown")
            counts[k] = counts.get(k, 0) + 1
        spec = _read(p / "docs" / "PRODUCT_SPEC.md", 1200)
        stack = ""
        for line in spec.splitlines():
            if "栈" in line or "stack" in line.lower():
                stack = line.strip()[:160]
                break
        status = "unknown"
        if counts.get("failed"):
            status = "failed"
        elif counts.get("pending"):
            status = "in_progress"
        elif tl and counts.get("completed") == len(tl):
            status = "completed"
        elif tl:
            status = "in_progress"
        gs = gates.get(p.name, [])
        baseline = any(g.get("kind") == "product_baseline" and
                       str(g.get("status", "")).startswith(("approved", "signed"))
                       for g in gs)
        signed = any(g.get("kind") == "final_acceptance" and
                     g.get("status") in ("signed", "signed_cooling", "revoked")
                     for g in gs)
        last = 0
        try:
            cand = [p / "package.json", p / "server.py", p / "README.md"]
            for sub in ("docs", "src"):
                d = p / sub
                if d.is_dir():
                    cand.extend([x for x in d.rglob("*") if x.is_file()][:200])
            last = max([x.stat().st_mtime for x in cand if x.is_file()] or
                       [p.stat().st_mtime])
        except Exception:
            pass
        lsn = [str(x.get("lesson") or x.get("title") or "")[:200]
               for x in lessons if p.name in str(x) or p.name in json.dumps(
                   x, ensure_ascii=False)]
        projects.append({
            "name": p.name, "path": str(p.relative_to(root)),
            "status": status, "tasks": counts,
            "baseline_approved": baseline, "final_signed": signed,
            "gates": gs[-6:], "stack": stack,
            "has_tech_brief": (p / "docs" / "TECH_BRIEF.md").is_file(),
            "has_web_research": (p / "docs" / "WEB_RESEARCH.md").is_file(),
            "spec_head": spec[:300].replace("\n", " "),
            "lessons": lsn[-3:],
            "last_mtime": last,
            "stale_days": round((time.time() - last) / 86400, 1) if last else None,
        })
    out = {"schema": "dgtf.project_memory.v1",
           "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "projects": projects}
    try:
        mp = root / "dgtf_memory" / "project_memory.json"
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
    except Exception:
        pass
    return out


def query_projects(root, text, limit=10):
    q = str(text or "").strip().lower()
    data = index_projects(root)
    rows = data.get("projects") or []
    if q:
        rows = [x for x in rows if q in json.dumps(x, ensure_ascii=False).lower()]
    return {"schema": "dgtf.project_memory.query.v1", "query": q,
            "count": len(rows), "projects": rows[:max(1, limit)]}


def proactive_scan(root):
    root = Path(root)
    idx = index_projects(root)
    props = []
    for p in idx.get("projects") or []:
        name = p["name"]
        if p["status"] == "failed":
            props.append({"priority": "P1", "kind": "failed_tasks",
                          "project": name,
                          "reason": "存在失败任务：%s" % p["tasks"].get("failed"),
                          "action": "失败修复 " + p["path"]})
        if p.get("stale_days") is not None and p["stale_days"] > 7 and p["status"] != "completed":
            props.append({"priority": "P2", "kind": "stale_project",
                          "project": name,
                          "reason": "%.1f 天无更新且未完成" % p["stale_days"],
                          "action": "项目体检 " + p["path"]})
        if not p.get("baseline_approved"):
            props.append({"priority": "P2", "kind": "baseline_missing",
                          "project": name,
                          "reason": "基线未批准",
                          "action": "自主立项/确认基线 " + p["path"]})
        elif not p.get("final_signed") and p["status"] == "completed":
            props.append({"priority": "P2", "kind": "final_signoff_missing",
                          "project": name,
                          "reason": "已完成但未最终签署",
                          "action": "自主验收 " + p["path"]})
    # release state
    st = _json(root / "dgtf_memory" / "autonomy" / "self_release_state.json", {})
    if str(st.get("last_result")) == "failed":
        props.append({"priority": "P1", "kind": "self_release_failed",
                      "project": "-",
                      "reason": "最近自发布失败：" + str(st.get("last_error") or ""),
                      "action": "自发布状态"})
    # ecosystem
    eco = _json(root / "docs" / "ECOSYSTEM_GRAPH.json", {})
    bal = eco.get("balance") or {}
    if str(bal.get("status")) not in ("balanced", "") and not bal.get("critical_ok", True):
        props.append({"priority": "P1", "kind": "ecosystem_degraded",
                      "project": "-", "reason": "生态不平衡", "action": "生态修复"})
    # dependency proposals
    try:
        for p in (root / "projects").glob("*/docs/DEPENDENCY_PROPOSALS.json"):
            d = _json(p, {})
            risky = [x for x in (d.get("proposals") or [])
                     if x.get("risk") == "review"]
            if risky:
                props.append({"priority": "P2", "kind": "dependency_review",
                              "project": p.parent.parent.name,
                              "reason": "有 %d 个依赖需复核" % len(risky),
                              "action": "依赖提案 " + p.parent.parent.name})
    except Exception:
        pass
    props.sort(key=lambda x: (x.get("priority") or "P3", x.get("project") or ""))
    out = {"schema": "dgtf.proactive_proposals.v1",
           "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "count": len(props), "proposals": props[:100]}
    try:
        fp = root / "dgtf_memory" / "autonomy" / "proactive_proposals.json"
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
    except Exception:
        pass
    return out
