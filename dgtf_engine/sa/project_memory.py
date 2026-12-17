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
        # ★ 2026-12-17（App 2.16.650）：同一个「任务状态」不要让两处解析。
        #   TASKS.json 是立项清单（常保留已失败的旧手工任务），TASK_STATE.json
        #   是自主交付后的真实终态；后者存在时必须作为状态真相源，否则
        #   项目永久卡在 failed_tasks / degraded 65，修无可修。
        state = _json(p / "docs" / "TASK_STATE.json", {})
        st_tasks = state.get("tasks") if isinstance(state, dict) else None
        if st_tasks:
            if isinstance(st_tasks, dict):
                tl = []
                for _tid, _v in st_tasks.items():
                    _row = dict(_v) if isinstance(_v, dict) else {"status": _v}
                    _row["id"] = _row.get("id") or _tid
                    tl.append(_row)
            elif isinstance(st_tasks, list):
                tl = [dict(x) for x in st_tasks if isinstance(x, dict)]
            for _t in tl:
                if str(_t.get("status") or "") == "done":
                    _t["status"] = "completed"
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
        _low = spec.lower()
        if "react" in _low or "vite" in _low:
            stack = "Vite + React + TypeScript"
        elif "python" in _low:
            stack = "Python stdlib API + SQLite"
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
    _w = {"P1": 100, "P2": 60, "P3": 30}
    for x in props:
        x["score"] = _w.get(str(x.get("priority") or "P3"), 30)
        if x.get("kind") in ("failed_tasks", "self_release_failed",
                             "ecosystem_degraded"):
            x["score"] += 20
        elif x.get("kind") in ("stale_project", "dependency_review"):
            x["score"] += 5
    props.sort(key=lambda x: (-int(x.get("score") or 0),
                              x.get("project") or ""))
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


def portfolio(root):
    idx = index_projects(root)
    rows = []
    total = 0.0
    for p in idx.get("projects") or []:
        score = 100.0
        reasons = []
        t = p.get("tasks") or {}
        if t.get("failed"):
            score -= 20
            reasons.append("failed_tasks")
        if not p.get("baseline_approved"):
            score -= 15
            reasons.append("baseline_missing")
        if p.get("status") == "completed" and not p.get("final_signed"):
            score -= 10
            reasons.append("unsigned")
        if p.get("stale_days") is not None and p["stale_days"] > 7 \
                and p.get("status") != "completed":
            score -= min(20, 5 + p["stale_days"])
            reasons.append("stale")
        if p.get("has_web_research"):
            score += 3
        score = max(0.0, min(100.0, score))
        total += score
        rows.append({"project": p["name"], "status": p["status"],
                     "score": round(score, 1), "reasons": reasons,
                     "signed": p.get("final_signed"),
                     "stale_days": p.get("stale_days")})
    rows.sort(key=lambda x: (x["score"], x.get("stale_days") or 0))
    overall = round(total / max(1, len(rows)), 1)
    hist = []
    try:
        hp = Path(root) / "dgtf_memory" / "portfolio_history.jsonl"
        hist = [json.loads(x) for x in hp.read_text(encoding="utf-8").splitlines()[-365:] if x.strip()]
    except Exception:
        hist = []
    today = time.strftime("%Y-%m-%d")
    if not hist or hist[-1].get("date") != today:
        hist.append({"date": today, "overall": overall, "count": len(rows)})
        try:
            hp.parent.mkdir(parents=True, exist_ok=True)
            with hp.open("a", encoding="utf-8") as f:
                f.write(json.dumps(hist[-1], ensure_ascii=False) + "\n")
        except Exception:
            pass
    alerts = []
    try:
        if len(hist) >= 2:
            diff = float(hist[-1].get("overall") or 0) - float(hist[-2].get("overall") or 0)
            if diff <= -10:
                alerts.append({"kind": "score_drop", "delta": round(diff, 1),
                               "from": hist[-2].get("date"),
                               "to": hist[-1].get("date")})
        if overall < 70:
            alerts.append({"kind": "score_low", "overall": overall})
    except Exception:
        pass
    out = {"schema": "dgtf.project_portfolio.v1",
           "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "overall": overall, "count": len(rows),
           "alerts": alerts,
           "history": hist[-120:],
           "completed": sum(1 for x in rows if x["status"] == "completed"),
           "failed": sum(1 for x in rows if x["status"] == "failed"),
           "attention": [x for x in rows if x["score"] < 80][:10],
           "projects": rows[:50]}
    try:
        fp = Path(root) / "dgtf_memory" / "project_portfolio.json"
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
    except Exception:
        pass
    return out


def template_index(root):
    idx = index_projects(root)
    groups = {}
    for p in idx.get("projects") or []:
        stack = str(p.get("stack") or "").strip() or "unknown"
        key = "vite-react-ts" if ("react" in stack.lower() or "vite" in stack.lower()) \
            else ("python-api" if "python" in stack.lower() else "other")
        groups.setdefault(key, []).append(p["name"])
    patterns = []
    for k, names in groups.items():
        patterns.append({"pattern": k, "count": len(names),
                         "projects": names[:10],
                         "reuse": ("Vite+React+TS 脚手架、Vitest、质量门模板"
                                   if k == "vite-react-ts" else
                                   ("Python stdlib API + SQLite 模板"
                                    if k == "python-api" else "通用文档/交付模板"))})
    out = {"schema": "dgtf.templates.v1",
           "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "patterns": patterns,
           "shared_docs": ["docs/PRODUCT_SPEC.md", "docs/TASKS.json",
                           "docs/ACCEPTANCE.json", "docs/TECH_BRIEF.md",
                           "docs/WEB_RESEARCH.md", "manifest.json"]}
    try:
        fp = Path(root) / "dgtf_memory" / "templates.json"
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
    except Exception:
        pass
    return out

def scaffold_from_template(root, name, kind="vite", components=None):
    import shutil
    comps = {str(x).strip().lower() for x in (components or []) if str(x).strip()}
    root = Path(root)
    name = "".join(c for c in str(name) if c.isalnum() or c in "-_")
    if not name:
        return {"ok": False, "error": "bad_name"}
    dst = root / "projects" / name
    if dst.exists():
        return {"ok": False, "error": "project_exists", "path": str(dst)}
    idx = index_projects(root)
    source = None
    for p in idx.get("projects") or []:
        if p.get("status") == "completed" and p.get("final_signed"):
            source = root / p["path"]
            break
    if source is None:
        for p in idx.get("projects") or []:
            if (root / p["path"] / "package.json").is_file():
                source = root / p["path"]
                break
    dst.mkdir(parents=True, exist_ok=True)
    copied = []
    if source is not None and (source / "package.json").is_file():
        for rel in ("package.json", "vite.config.ts", "tsconfig.json",
                    "index.html", "src/main.tsx", "src/App.tsx",
                    "src/App.css", "src/setupTests.ts", ".gitignore"):
            s = source / rel
            if not s.is_file():
                continue
            d = dst / rel
            d.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s, d)
            copied.append(rel)
    if not copied:
        (dst / "src").mkdir(parents=True, exist_ok=True)
        (dst / "package.json").write_text(json.dumps({
            "name": name, "private": True, "version": "0.1.0",
            "type": "module",
            "scripts": {"dev": "vite", "build": "vite build",
                        "test": "vitest run"},
            "dependencies": {"react": "^18.3.1", "react-dom": "^18.3.1"}},
            ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (dst / "src" / "App.tsx").write_text(
            "export default function App(){return <main>" + name +
            "</main>}\n", encoding="utf-8")
        copied = ["package.json", "src/App.tsx"]
    extras = []
    if "header" in comps:
        (dst / "src" / "components").mkdir(parents=True, exist_ok=True)
        (dst / "src" / "components" / "Header.tsx").write_text(
            "export function Header(){return <header>Header</header>}\n",
            encoding="utf-8")
        extras.append("src/components/Header.tsx")
    if "router" in comps:
        (dst / "src" / "lib").mkdir(parents=True, exist_ok=True)
        (dst / "src" / "lib" / "router.ts").write_text(
            "export const routes = [{path: '/'}];\n", encoding="utf-8")
        extras.append("src/lib/router.ts")
    if "api" in comps:
        (dst / "server.py").write_text(
            "from http.server import BaseHTTPRequestHandler, HTTPServer\n",
            encoding="utf-8")
        extras.append("server.py")
    if kind in ("combo", "fullstack", "react_api"):
        (dst / "api").mkdir(parents=True, exist_ok=True)
        (dst / "api" / "server.py").write_text(
            "from http.server import BaseHTTPRequestHandler, HTTPServer\n\n"
            "class H(BaseHTTPRequestHandler):\n"
            "    def do_GET(self):\n"
            "        self.send_response(200); self.end_headers()\n"
            "        self.wfile.write(b\"ok\")\n",
            encoding="utf-8")
        (dst / "src" / "lib").mkdir(parents=True, exist_ok=True)
        (dst / "src" / "lib" / "api.ts").write_text(
            "export const API_BASE = \"http://127.0.0.1:8765\";\n",
            encoding="utf-8")
        (dst / "src" / "lib" / "api.test.ts").write_text(
            "import { describe, it, expect } from 'vitest';\n"
            "import { API_BASE } from './api';\n"
            "describe('api', () => { it('base', () => { expect(API_BASE).toContain('http'); }); });\n",
            encoding="utf-8")
        extras.extend(["api/server.py", "src/lib/api.ts", "src/lib/api.test.ts"])
    (dst / "docs").mkdir(parents=True, exist_ok=True)
    (dst / "docs" / "TEMPLATE.md").write_text(
        "# 模板来源\n\n- name: " + name + "\n- kind: " + kind +
        "\n- source: " + (str(source.relative_to(root)) if source else "builtin") +
        "\n- files: " + str(copied) + "\n- extras: " + str(extras) + "\n",
        encoding="utf-8")
    (dst / "README.md").write_text(
        "# " + name + "\n\n由 SA 模板复用生成。\n", encoding="utf-8")
    return {"ok": True, "path": str(dst.relative_to(root)),
            "source": str(source.relative_to(root)) if source else "builtin",
            "files": copied, "extras": extras}
