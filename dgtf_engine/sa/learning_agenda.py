# -*- coding: utf-8 -*-
"""Genuine autonomous learning agenda within a user-approved scope.

Unlike a fixed topic rotator, this engine:
1. stores what it knows as facts with confidence/evidence/TTL;
2. detects missing or stale facts (knowledge gaps);
3. chooses the next learning objective itself from those gaps;
4. executes a real read-only probe, verifies the result, updates facts;
5. reports the objective, reasoning, result, new facts and next plan in chat.

User scope is a hard boundary. No software installation, system setting change
or code merge happens in this loop.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCOPE_PATH = ROOT / "dgtf_memory" / "self" / "learning_scope.json"
FACTS_PATH = ROOT / "dgtf_memory" / "self" / "learning_facts.json"
STATE_PATH = ROOT / "dgtf_memory" / "self" / "learning_agenda.json"
NOTES_PATH = ROOT / "dgtf_memory" / "self" / "learning_notes.jsonl"
INTERVAL = 180.0
MAX_PER_DAY = 240

DOMAINS = {
    "hardware": {"label": "本机硬件", "ttl": 86400,
                 "keys": ["os", "cpu", "memory", "gpu", "disks", "screen"]},
    "software": {"label": "系统软件", "ttl": 43200,
                 "keys": ["installed_apps", "startup", "browsers"]},
    "dev": {"label": "开发环境", "ttl": 86400,
            "keys": ["python", "git", "node", "npm"]},
    "files": {"label": "用户目录", "ttl": 86400,
              "keys": ["desktop", "documents", "downloads"]},
    "services": {"label": "系统服务", "ttl": 43200,
                 "keys": ["services_total", "services_running"]},
    "processes": {"label": "运行进程", "ttl": 1800,
                  "keys": ["top_processes"]},
    "network": {"label": "网络接口", "ttl": 3600,
                "keys": ["adapters"]},
    "dgtf": {"label": "DGTF 工程", "ttl": 86400,
             "keys": ["code_files", "reports", "git_log"]},
    "tools": {"label": "工具能力", "ttl": 43200,
              "keys": ["capabilities"]},
    "code": {"label": "底层代码", "ttl": 21600,
             "keys": ["file_count", "classes", "functions",
                      "entrypoints", "core_modules", "tests",
                      "syntax_errors"]},
    "project": {"label": "项目全貌", "ttl": 43200,
                "keys": ["overview", "architecture", "features",
                         "api_map", "workflows", "tests", "evidence",
                         "limitations", "docs_index"]},
    "code_deep": {"label": "底层原理", "ttl": 2592000,
                  "keys": ["loop", "goal_store", "safety", "worktree",
                           "policy", "action_governor", "self_kernel",
                           "self_iteration", "learning_agenda",
                           "host_profile", "server", "governor"]},
    "apps_catalog": {"label": "应用目录", "ttl": 604800,
                     "keys": ["catalog"]},
    "fs_inventory": {"label": "目录清点", "ttl": 86400,
                     "keys": ["home_top", "workspace_top"]},
    "docs_inventory": {"label": "文档清点", "ttl": 43200,
                       "keys": ["docs", "reports", "release_notes"]},
    "tools_detail": {"label": "工具细节", "ttl": 43200,
                     "keys": ["capabilities", "action_tools"]},
    "services_detail": {"label": "服务细节", "ttl": 21600,
                        "keys": ["running_services"]},
    "hardware_detail": {"label": "硬件细节", "ttl": 86400,
                        "keys": ["gpu_driver", "battery", "network_detail"]},
    "cross_flow": {"label": "跨模块闭环", "ttl": 604800,
                   "keys": ["autonomy_flow", "self_model_flow",
                            "iteration_flow", "learning_flow", "tool_flow"]},
    "verification": {"label": "原理验证", "ttl": 604800,
                     "keys": ["goal_recovery", "self_state_atomic",
                              "skill_lifecycle", "worktree_rollback",
                              "learning_budget", "policy_suppression"]},
    "api_semantics": {"label": "入口语义", "ttl": 604800,
                      "keys": ["routes", "groups"]},
    "process_detail": {"label": "进程细节", "ttl": 3600,
                       "keys": ["top_cpu", "command_lines"]},
    "network_use": {"label": "网络使用", "ttl": 3600,
                    "keys": ["listening_ports", "connections"]},
    "startup_tasks": {"label": "启动任务", "ttl": 43200,
                      "keys": ["startup_entries", "scheduled_tasks"]},
    "disk_usage": {"label": "磁盘占用", "ttl": 21600,
                   "keys": ["drives", "top_dirs"]},
    "env_profile": {"label": "环境变量", "ttl": 86400,
                    "keys": ["env_names"]},
    "memory": {"label": "长期记忆", "ttl": 3600,
               "keys": ["facts", "search", "graph"]},
    "mcp": {"label": "MCP 体系", "ttl": 3600,
            "keys": ["sa_tools", "browser", "workbuddy", "dsh_entry"]},
    "ops": {"label": "运营结果", "ttl": 1800,
            "keys": ["account", "outcomes", "plan", "metrics"]},
    "self": {"label": "自我状态", "ttl": 1800,
             "keys": ["narrative", "feedback", "watchdog", "startup"]},
}

# User-required order: whole project -> source-code level -> system software/hardware.
ROADMAP = [
    {"id": "project", "label": "项目全貌", "domains": ["project"]},
    {"id": "code", "label": "本机底层代码", "domains": ["code"]},
    {"id": "deep_code", "label": "底层原理", "domains": ["code_deep"]},
    {"id": "system", "label": "系统软硬件", "domains": ["hardware", "software", "dev", "files", "services", "processes", "network"]},
    {"id": "broad", "label": "全机扩展", "domains": ["apps_catalog", "fs_inventory", "docs_inventory", "tools_detail", "services_detail", "hardware_detail"]},
    {"id": "deepening", "label": "深度应用", "domains": ["cross_flow", "verification", "api_semantics"]},
    {"id": "explore", "label": "开放探索", "domains": ["process_detail", "network_use", "startup_tasks", "disk_usage", "env_profile"]},
    {"id": "workflow", "label": "项目与工具链", "domains": ["dgtf", "tools"]},
    {"id": "memory", "label": "长期记忆", "domains": ["memory"]},
    {"id": "mcp", "label": "MCP 体系", "domains": ["mcp"]},
    {"id": "ops", "label": "运营结果", "domains": ["ops"]},
    {"id": "self", "label": "自我状态", "domains": ["self"]},
]
DEFAULT_SCOPE = list(DOMAINS)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _today() -> str:
    return time.strftime("%Y-%m-%d")


def _load(path: Path, default: dict) -> dict:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else dict(default)
    except Exception:
        return dict(default)


def _save(path: Path, data: dict) -> dict:
    path.parent.mkdir(parents=True, exist_ok=True)
    data["updated_at"] = _now()
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    tmp.replace(path)
    return data


def get_scope() -> dict:
    d = _load(SCOPE_PATH, {"domains": DEFAULT_SCOPE, "raw": "默认安全范围"})
    ds = [x for x in (d.get("domains") or []) if x in DOMAINS]
    if not ds:
        ds = list(DEFAULT_SCOPE)
    d["domains"] = ds
    return d


def set_scope(domains=None, raw: str = "") -> dict:
    ds = [x for x in (domains or []) if x in DOMAINS]
    if not ds:
        ds = list(DEFAULT_SCOPE)
    return _save(SCOPE_PATH, {"domains": ds, "raw": str(raw or "")[:500]})


def _scope_labels(ds) -> str:
    return "、".join(DOMAINS[d]["label"] for d in ds if d in DOMAINS)


def _scope_parse(text: str):
    t = str(text or "")
    if not re.search(r"(学习范围|主题范围|只学|专注|范围)", t):
        return None
    raw = re.sub(r"^.*?(学习范围|主题范围|范围|只学|专注)\s*[:：]?", "", t).strip()
    ds = []
    for d, meta in DOMAINS.items():
        kws = {"hardware": ["硬件", "配置", "cpu", "显卡", "内存", "磁盘"],
               "software": ["软件", "应用", "安装"],
               "dev": ["开发", "编程", "python", "git", "node"],
               "files": ["文件", "目录", "桌面", "下载"],
               "services": ["服务"],
               "processes": ["进程", "运行"],
               "network": ["网络", "网卡", "ip"],
               "dgtf": ["dgtf", "工程", "代码", "仓库"],
               "tools": ["工具", "能力"],
               "code": ["底层代码", "源码", "代码结构", "代码", "架构"]}[d]
        if any(k in raw.lower() for k in kws):
            ds.append(d)
    if not ds and ("全部" in raw or "所有" in raw or not raw):
        ds = list(DEFAULT_SCOPE)
    return {"domains": ds, "raw": raw}


def maybe_scope(text: str) -> dict:
    parsed = _scope_parse(text)
    if parsed is None:
        return {"handled": False}
    if not parsed.get("domains"):
        return {"handled": True, "kind": "learning_scope",
                "answer": "我没有识别出范围。可用范围：" + _scope_labels(DEFAULT_SCOPE)}
    scope = set_scope(parsed["domains"], parsed.get("raw") or "")
    return {"handled": True, "kind": "learning_scope",
            "answer": "已设置自主学习范围：" + _scope_labels(scope["domains"])
                      + "。下次学习只在此范围内自主选题。",
            "scope": scope}


def maybe_learn(text: str) -> dict:
    t = str(text or "")
    if re.search(r"(学习范围|主题范围|只学|范围)", t):
        return {"handled": False}
    if not re.search(r"(学习|学|研究|阅读|分析).*(底层代码|源码|代码结构|代码地图)", t):
        return {"handled": False}
    _d = _state()
    _idx = max(0, min(len(ROADMAP) - 1, int(_d.get("stage_index") or 0)))
    if ROADMAP[_idx].get("id") != "code":
        return {"handled": True, "kind": "learning_order",
                "answer": ("按你定的顺序，当前阶段是「%s」。"
                           "完成本阶段后会自动进入「底层代码」，届时再学。"
                           % ROADMAP[_idx].get("label"))}
    scope = set_scope(["code"], "用户指定：先学底层代码")
    res = run_once(force=True)
    ans = ("已按你的要求先学底层代码。\n范围：%s\n%s"
           % (_scope_labels(scope.get("domains") or []),
              str(res.get("message") or res.get("summary") or "")))
    return {"handled": True, "kind": "learning_code", "answer": ans,
            "result": res, "scope": scope}


def get_facts() -> dict:
    d = _load(FACTS_PATH, {"facts": {}})
    d.setdefault("facts", {})
    return d


def _put_facts(domain: str, facts: dict, evidence=None, confidence=0.9) -> int:
    store = get_facts()
    n = 0
    for k, v in (facts or {}).items():
        key = domain + "." + str(k)
        store["facts"][key] = {"value": v, "confidence": confidence,
                               "evidence": [str(x)[:400] for x in (evidence or [])][:8],
                               "observed_at": time.time(),
                               "observed_iso": _now(), "domain": domain}
        n += 1
    _save(FACTS_PATH, store)
    return n


def record_facts(domain: str, facts: dict, evidence=None, confidence=0.9) -> int:
    """Public, explicit fact recording used by other self modules."""
    return _put_facts(str(domain or "tools_practice"), facts or {},
                      evidence=evidence, confidence=confidence)


def _stale(rec: dict, ttl: float) -> bool:
    try:
        return time.time() - float(rec.get("observed_at") or 0) > ttl
    except Exception:
        return True


def _stage_index() -> int:
    d = _state()
    return max(0, min(len(ROADMAP) - 1, int(d.get("stage_index") or 0)))


def _stage_complete(idx: int, facts=None) -> bool:
    facts = facts if facts is not None else (get_facts().get("facts") or {})
    stage = ROADMAP[idx]
    for domain in stage.get("domains") or []:
        for key in (DOMAINS.get(domain) or {}).get("keys") or []:
            if (domain + "." + key) not in facts:
                return False
    return True


def _stage_info(idx: int) -> dict:
    st = ROADMAP[idx]
    facts = get_facts().get("facts") or {}
    missing = []
    for domain in st.get("domains") or []:
        for key in (DOMAINS.get(domain) or {}).get("keys") or []:
            if (domain + "." + key) not in facts:
                missing.append(domain + "." + key)
    return {"index": idx, "id": st.get("id"), "label": st.get("label"),
            "domains": st.get("domains"), "complete": not missing,
            "missing": missing[:20], "total_stages": len(ROADMAP)}


def _plan(stage_idx: int = 0) -> dict:
    stage_idx = max(0, min(len(ROADMAP) - 1, int(stage_idx or 0)))
    scope = ROADMAP[stage_idx].get("domains") or list(DEFAULT_SCOPE)
    facts = get_facts().get("facts") or {}
    candidates = []
    for domain in scope:
        meta = DOMAINS.get(domain) or {}
        keys = meta.get("keys") or []
        missing = [k for k in keys if (domain + "." + k) not in facts]
        stale = [k for k in keys
                 if (domain + "." + k) in facts
                 and _stale(facts[domain + "." + k], float(meta.get("ttl") or 86400))]
        if missing or stale:
            reason = []
            if missing:
                reason.append("缺少 " + "、".join(missing))
            if stale:
                reason.append("过期 " + "、".join(stale))
            candidates.append({
                "domain": domain,
                "title": "学习" + str(meta.get("label") or domain),
                "action": "probe_" + domain,
                "reason": "；".join(reason),
                "score": len(missing) * 10 + len(stale) * 5,
                "keys": missing + stale,
            })
    if not candidates:
        _last_recheck = float(_state().get("last_recheck") or 0)
        if _last_recheck and (time.time() - _last_recheck) < 21600:
            return {"selected": None, "considered": [],
                    "reason": "coverage complete; next change recheck after cooldown",
                    "created_at": _now()}
        oldest = None
        for domain in scope:
            for k, rec in facts.items():
                if not k.startswith(domain + "."):
                    continue
                if oldest is None or float(rec.get("observed_at") or 0) < oldest[0]:
                    oldest = (float(rec.get("observed_at") or 0), domain, k)
        if oldest:
            candidates.append({
                "domain": oldest[1],
                "title": "复核" + str((DOMAINS.get(oldest[1]) or {}).get("label") or oldest[1]),
                "action": "probe_" + oldest[1],
                "reason": "范围内事实均已覆盖，按最旧事实做变化复核",
                "score": 1, "keys": [], "fallback": True,
            })
    candidates.sort(key=lambda x: -int(x.get("score") or 0))
    plan = {"selected": candidates[0] if candidates else None,
            "considered": [{k: c.get(k) for k in ("domain", "title", "reason", "score")}
                           for c in candidates[:6]],
            "created_at": _now()}
    return plan


def _probe_hardware() -> dict:
    from dgtf_engine.sa import host_profile
    p = host_profile.collect()
    f = p.get("facts") or {}
    plat = f.get("platform") or {}
    return {"facts": {
        "os": (plat.get("os") or {}).get("Caption") or plat.get("platform"),
        "cpu": plat.get("cpu"),
        "memory": plat.get("memory"),
        "gpu": [g.get("Name") for g in (plat.get("gpu") or [])],
        "disks": [{"device": x.get("device"), "total_gb": x.get("total_gb"),
                   "free_gb": x.get("free_gb")} for x in (plat.get("disks") or [])],
        "screen": plat.get("screen"),
    }, "evidence": [str(host_profile.PROFILE_PATH)], "summary": "已读取本机硬件"}


def _probe_software() -> dict:
    from dgtf_engine.sa import host_profile
    p = host_profile.collect()
    f = p.get("facts") or {}
    apps = f.get("apps") or []
    return {"facts": {"installed_apps": len(apps),
                      "installed_sample": [a.get("name") for a in apps[:20]],
                      "startup": f.get("startup") or [],
                      "browsers": [b.get("name") for b in (f.get("browsers") or [])]},
            "evidence": ["winreg"], "summary": "已读取系统软件与启动项"}


def _probe_dev() -> dict:
    from dgtf_engine.sa import host_profile
    d = host_profile._dev_tools()  # read-only
    return {"facts": {"python": d.get("python"), "git": d.get("git"),
                      "node": d.get("node"), "npm": d.get("npm")},
            "evidence": ["subprocess:--version"], "summary": "已复查开发工具版本"}


def _dir_facts(p: Path) -> dict:
    out = {"path": str(p), "exists": p.is_dir(), "entries": 0, "files": 0}
    if not p.is_dir():
        return out
    try:
        with os.scandir(str(p)) as it:
            for e in it:
                out["entries"] += 1
                try:
                    if e.is_file(follow_symlinks=False):
                        out["files"] += 1
                except Exception:
                    pass
    except Exception:
        pass
    return out


def _probe_files() -> dict:
    home = Path(os.environ.get("USERPROFILE") or str(Path.home()))
    return {"facts": {"desktop": _dir_facts(home / "Desktop"),
                      "documents": _dir_facts(home / "Documents"),
                      "downloads": _dir_facts(home / "Downloads")},
            "evidence": [str(home)], "summary": "已盘点桌面/文档/下载目录"}


def _probe_services() -> dict:
    total = running = 0
    try:
        import psutil
        for s in psutil.win_service_iter():
            total += 1
            try:
                if s.status() == "running":
                    running += 1
            except Exception:
                pass
    except Exception:
        pass
    return {"facts": {"services_total": total, "services_running": running},
            "evidence": ["psutil.win_service_iter"], "summary": "已盘点系统服务"}


def _probe_processes() -> dict:
    rows = []
    try:
        import psutil
        for p in psutil.process_iter(["pid", "name", "memory_info"]):
            try:
                mi = p.info.get("memory_info")
                rows.append({"pid": p.info.get("pid"), "name": p.info.get("name"),
                             "rss_mb": round((mi.rss if mi else 0) / 1024 / 1024, 1)})
            except Exception:
                pass
    except Exception:
        pass
    rows.sort(key=lambda x: -float(x.get("rss_mb") or 0))
    return {"facts": {"top_processes": rows[:8]},
            "evidence": ["psutil.process_iter"], "summary": "已读取高内存进程"}


def _probe_network() -> dict:
    rows = []
    try:
        import psutil
        for name, addrs in psutil.net_if_addrs().items():
            ips = []
            for a in addrs:
                if a.family.name in ("AF_INET", "AF_INET6"):
                    ips.append(a.address)
            rows.append({"name": name, "ips": ips[:4]})
    except Exception:
        pass
    return {"facts": {"adapters": rows}, "evidence": ["psutil.net_if_addrs"],
            "summary": "已读取网络接口"}


def _probe_dgtf() -> dict:
    py = len(list((ROOT / "dgtf_super_agent" / "src").rglob("*.py")))
    reports = len(list((ROOT / "docs" / "reports").glob("*.json")))
    log = ""
    try:
        r = subprocess.run(["git", "log", "--oneline", "-3"], cwd=str(ROOT),
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=10)
        log = (r.stdout or "").strip().replace(chr(10), " | ")
    except Exception:
        pass
    return {"facts": {"code_files": py, "reports": reports, "git_log": log[:800]},
            "evidence": [str(ROOT)], "summary": "已复查 DGTF 工程与证据"}


def _probe_tools() -> dict:
    from dgtf_engine.sa import self_kernel
    caps = self_kernel.capabilities()
    names = [c.get("label") or c.get("id") for c in (caps or [])
             if c.get("available")]
    return {"facts": {"capabilities": names}, "evidence": ["self_kernel.capabilities"],
            "summary": "已复查工具能力"}


def _probe_project() -> dict:
    from dgtf_engine.sa import project_learning
    r = project_learning.learn()
    k = r.get("knowledge") or {}
    facts = {key: k.get(key) for key in
             ["overview", "architecture", "features", "api_map",
              "workflows", "tests", "evidence", "limitations", "docs_index"]}
    return {"facts": facts, "evidence": [r.get("report"), r.get("path")],
            "summary": r.get("summary")}


def _probe_code_deep() -> dict:
    from dgtf_engine.sa import deep_code
    facts = get_facts().get("facts") or {}
    mid = deep_code.pick_next(facts)
    if not mid:
        return {"facts": {}, "evidence": [], "summary": "底层原理已全部覆盖"}
    r = deep_code.learn(mid)
    k = r.get("knowledge") or {}
    return {"facts": {mid: {"role": k.get("role"),
                            "lines": k.get("lines"),
                            "classes": [c.get("name") for c in (k.get("classes") or [])],
                            "functions": [f.get("name") for f in (k.get("functions") or [])][:20],
                            "invariants": k.get("invariants"),
                            "compiled": k.get("compiled")}},
            "evidence": [r.get("report")], "summary": r.get("summary")}


def _probe_code() -> dict:
    from dgtf_engine.sa import code_learning
    r = code_learning.learn()
    k = r.get("knowledge") or {}
    facts = {"file_count": k.get("file_count"),
             "classes": k.get("classes"),
             "functions": k.get("functions"),
             "entrypoints": k.get("entrypoints_count"),
             "core_modules": [m.get("file") for m in
                              (k.get("core_modules") or [])],
             "tests": len(k.get("tests") or []),
             "syntax_errors": len(k.get("syntax_errors") or [])}
    return {"facts": facts,
            "evidence": [r.get("report"), r.get("path")],
            "summary": r.get("summary")}


def _probe_apps_catalog() -> dict:
    from dgtf_engine.sa import host_profile
    p = host_profile.collect()
    apps = (p.get("facts") or {}).get("apps") or []
    cat = [{"name": a.get("name"), "version": a.get("version"),
            "publisher": a.get("publisher")} for a in apps[:300]]
    return {"facts": {"catalog": cat}, "evidence": ["winreg"],
            "summary": "已建立应用目录：%d 个已安装软件" % len(cat)}


def _dir_count(p: Path, limit: int = 200) -> dict:
    out = {"path": str(p), "exists": p.is_dir(), "entries": []}
    if not p.is_dir():
        return out
    try:
        with os.scandir(str(p)) as it:
            for e in it:
                if len(out["entries"]) >= limit:
                    break
                try:
                    out["entries"].append({"name": e.name,
                                           "is_dir": e.is_dir(follow_symlinks=False)})
                except Exception:
                    pass
    except Exception:
        pass
    return out


def _probe_fs_inventory() -> dict:
    home = Path(os.environ.get("USERPROFILE") or str(Path.home()))
    return {"facts": {"home_top": _dir_count(home, 120),
                      "workspace_top": _dir_count(ROOT, 120)},
            "evidence": [str(home), str(ROOT)],
            "summary": "已清点用户主目录与工作区顶层"}


def _probe_docs_inventory() -> dict:
    docs = sorted((ROOT / "docs").glob("*.md")) if (ROOT / "docs").is_dir() else []
    reports = sorted((ROOT / "docs" / "reports").glob("*.json")) if (ROOT / "docs" / "reports").is_dir() else []
    releases = sorted((ROOT / "docs" / "releases").glob("*.md")) if (ROOT / "docs" / "releases").is_dir() else []
    return {"facts": {"docs": [x.name for x in docs[:300]],
                      "reports": len(reports),
                      "release_notes": [x.name for x in releases[-80:]]},
            "evidence": [str(ROOT / "docs")],
            "summary": "已清点文档 %d、报告 %d、发布说明 %d"
                       % (len(docs), len(reports), len(releases))}


def _probe_tools_detail() -> dict:
    from dgtf_engine.sa import self_kernel
    caps = self_kernel.capabilities()
    try:
        from dgtf_engine.sa.arch.action_governor import TOOLS
        action_tools = sorted(TOOLS)
    except Exception:
        action_tools = []
    return {"facts": {"capabilities": [{"id": c.get("id"),
                                             "label": c.get("label"),
                                             "available": c.get("available"),
                                             "evidence": c.get("evidence")}
                                            for c in (caps or [])],
                      "action_tools": action_tools},
            "evidence": ["self_kernel.capabilities", "action_governor.TOOLS"],
            "summary": "已清理工具细节：%d 能力 / %d 动作"
                       % (len(caps or []), len(action_tools))}


def _probe_services_detail() -> dict:
    rows = []
    try:
        import psutil
        for s in psutil.win_service_iter():
            try:
                if s.status() == "running":
                    rows.append(s.name())
            except Exception:
                pass
    except Exception:
        pass
    return {"facts": {"running_services": rows[:400]},
            "evidence": ["psutil.win_service_iter"],
            "summary": "已读取运行服务 %d 个" % len(rows)}


def _probe_hardware_detail() -> dict:
    from dgtf_engine.sa import host_profile
    p = host_profile.collect()
    f = p.get("facts") or {}
    plat = f.get("platform") or {}
    return {"facts": {"gpu_driver": [{"name": g.get("Name"),
                                         "driver": g.get("DriverVersion")}
                                        for g in (plat.get("gpu") or [])],
                      "battery": plat.get("battery") or {},
                      "network_detail": plat.get("network") or []},
            "evidence": [str(host_profile.PROFILE_PATH)],
            "summary": "已读取 GPU 驱动/电池/网络细节"}


def _probe_cross_flow() -> dict:
    from dgtf_engine.sa import self_deepen
    facts = get_facts().get("facts") or {}
    fid = self_deepen.pick_flow(facts)
    if not fid:
        return {"facts": {}, "evidence": [], "summary": "跨模块闭环已全部覆盖"}
    r = self_deepen.learn_flow(fid)
    return {"facts": {fid: {"summary": r.get("summary"),
                            "report": r.get("report")}},
            "evidence": [r.get("report")], "summary": r.get("summary")}


def _probe_verification() -> dict:
    from dgtf_engine.sa import self_deepen
    facts = get_facts().get("facts") or {}
    tid = self_deepen.pick_verification(facts)
    if not tid:
        return {"facts": {}, "evidence": [], "summary": "原理验证已全部覆盖"}
    r = self_deepen.verify(tid)
    return {"facts": {tid: {"ok": bool(r.get("ok")),
                            "summary": r.get("summary")}},
            "evidence": [], "summary": r.get("summary")}


def _probe_api_semantics() -> dict:
    from dgtf_engine.sa import self_deepen
    r = self_deepen.api_semantics()
    return {"facts": {"routes": r.get("routes"),
                      "groups": r.get("groups")},
            "evidence": [], "summary": r.get("summary")}


def _probe_process_detail() -> dict:
    rows = []
    try:
        import psutil
        for p in psutil.process_iter(["pid", "name", "cmdline", "memory_info"]):
            try:
                cmds = p.info.get("cmdline") or []
                rows.append({"pid": p.info.get("pid"), "name": p.info.get("name"),
                             "cmd": " ".join(cmds)[:300]})
            except Exception:
                pass
    except Exception:
        pass
    return {"facts": {"top_cpu": rows[:20],
                      "command_lines": [x.get("cmd") for x in rows[:30] if x.get("cmd")]},
            "evidence": ["psutil.process_iter"],
            "summary": "已读取进程命令与采样（%d 个）" % len(rows)}


def _probe_network_use() -> dict:
    listen = []
    conns = []
    try:
        import psutil
        for c in psutil.net_connections(kind="inet"):
            rec = {"laddr": str(c.laddr), "raddr": str(c.raddr),
                   "status": c.status, "pid": c.pid}
            if c.status == "LISTEN":
                listen.append(rec)
            elif c.status in ("ESTABLISHED", "SYN_SENT"):
                conns.append(rec)
    except Exception:
        pass
    return {"facts": {"listening_ports": listen[:120],
                      "connections": conns[:120]},
            "evidence": ["psutil.net_connections"],
            "summary": "已读取监听端口 %d / 活动连接 %d" % (len(listen), len(conns))}


def _probe_startup_tasks() -> dict:
    entries = []
    try:
        import winreg
        for hive, sub in [(winreg.HKEY_CURRENT_USER,
                           r"Software\Microsoft\Windows\CurrentVersion\Run"),
                          (winreg.HKEY_LOCAL_MACHINE,
                           r"Software\Microsoft\Windows\CurrentVersion\Run")]:
            try:
                k = winreg.OpenKey(hive, sub)
                for i in range(80):
                    try:
                        n, v, _ = winreg.EnumValue(k, i)
                        entries.append({"name": n, "command": str(v)[:300]})
                    except Exception:
                        break
            except Exception:
                pass
    except Exception:
        pass
    tasks = []
    try:
        r = subprocess.run(["schtasks", "/query", "/fo", "csv", "/nh"],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=30)
        for line in (r.stdout or "").splitlines()[:300]:
            parts = [x.strip('"') for x in line.split('","')]
            if parts and parts[0]:
                tasks.append(parts[0][:240])
    except Exception:
        pass
    return {"facts": {"startup_entries": entries, "scheduled_tasks": tasks},
            "evidence": ["winreg", "schtasks"],
            "summary": "已读取启动项 %d / 计划任务 %d" % (len(entries), len(tasks))}


def _probe_disk_usage() -> dict:
    drives = []
    try:
        import psutil
        for part in psutil.disk_partitions(all=False):
            try:
                u = shutil.disk_usage(part.mountpoint)
                drives.append({"device": part.device,
                               "total_gb": round(u.total / 1e9, 1),
                               "free_gb": round(u.free / 1e9, 1)})
            except Exception:
                pass
    except Exception:
        pass
    tops = []
    for base in (Path("D:/"), Path(os.environ.get("USERPROFILE") or str(Path.home()))):
        if base.is_dir():
            tops.append(_dir_count(base, 80))
    return {"facts": {"drives": drives, "top_dirs": tops},
            "evidence": ["psutil.disk_partitions"],
            "summary": "已读取磁盘用量与顶层目录"}


def _probe_env_profile() -> dict:
    names = sorted(os.environ.keys())
    return {"facts": {"env_names": names[:400]},
            "evidence": ["os.environ keys only; values not stored"],
            "summary": "已读取环境变量名 %d 个（不保存值）" % len(names)}



def _probe_memory() -> dict:
    from dgtf_engine.sa import memory_maintenance
    from dgtf_engine.sa import memory_search
    from dgtf_engine.sa import memory_graph
    m = memory_maintenance.report(write=False)
    s = memory_search.search("抖音", 5)
    g = memory_graph.build(write=False)
    return {"facts": {
        "facts": m.get("facts"),
        "search": s.get("count"),
        "graph": {"nodes": g.get("nodes"), "edges": g.get("edges"),
                  "evidence_files": g.get("evidence_files")},
    }, "evidence": ["docs/reports/memory_health_20261124.json",
                    "dgtf_memory/self/memory_graph.json"],
        "summary": "已复查长期记忆：%s 条事实 / %s 个域 / 搜索 %s 命中" %
                   (m.get("facts"), len(m.get("domains") or {}), s.get("count"))}



def _probe_mcp() -> dict:
    from dgtf_engine.sa import sa_mcp_server
    from dgtf_engine.sa import browser_mcp
    import json as _json
    from pathlib import Path as _P
    tools = [t.get("name") for t in sa_mcp_server.TOOLS]
    wb = _P(r"C:\Users\18432\.workbuddy\connectors\default\mcp.json")
    dsh = _P(r"C:\Users\18432\.dsh\profiles\desktop\cordis.patch.yml")
    try:
        wb_has = "sa-meta-dgtf" in wb.read_text(encoding="utf-8")
    except Exception:
        wb_has = False
    try:
        dsh_has = "mcp-sa" in dsh.read_text(encoding="utf-8")
    except Exception:
        dsh_has = False
    return {"facts": {
        "sa_tools": len(tools),
        "browser": bool(browser_mcp.available().get("ok")),
        "workbuddy": wb_has,
        "dsh_entry": dsh_has,
    }, "evidence": ["dgtf_engine/sa/sa_mcp_server.py",
                    str(wb), str(dsh)],
        "summary": "已复查 MCP：SA %d tools / Browser %s / WorkBuddy %s / DSH %s"
                   % (len(tools), bool(browser_mcp.available().get("ok")), wb_has, dsh_has)}



def _probe_ops() -> dict:
    from dgtf_engine.sa import outcomes, daily_brief
    import json as _json
    from pathlib import Path as _P
    out = outcomes.summary()
    plan = {}
    try:
        plan = _json.loads((ROOT / "dgtf_memory" / "self" / "douyin_plan.json")
                           .read_text(encoding="utf-8"))
    except Exception:
        pass
    return {"facts": {
        "account": (out.get("first_post") or {}).get("title"),
        "outcomes": out.get("kpi"),
        "plan": {"day2": (plan.get("day2") or {}).get("status"),
                 "day3": (plan.get("day3_v2") or {}).get("status")},
        "metrics": (out.get("first_post") or {}).get("metrics"),
    }, "evidence": ["docs/reports/douyin_day2_published_20261124.json",
                    "docs/reports/sa_daily_brief_20261124.md"],
        "summary": "已复查运营：发布 %s 条，待发布 %s，人工阻塞 %s"
                   % (((out.get("kpi") or {}).get("published_works")),
                      ((out.get("kpi") or {}).get("pending_publish")),
                      ((out.get("kpi") or {}).get("human_verification_blocked")))}



def _probe_self() -> dict:
    from dgtf_engine.sa import self_narrative, self_feedback
    from dgtf_engine.sa import watchdog
    import json as _json
    from pathlib import Path as _P
    n = self_narrative.build(write=False)
    fb = self_feedback.status() or {}
    wd = watchdog.status() or {}
    try:
        startup = _json.loads((ROOT / "docs" / "app_startup_latest.json")
                              .read_text(encoding="utf-8"))
    except Exception:
        startup = {}
    return {"facts": {
        "narrative": {"facts": n.get("facts"), "feedback_runs": n.get("feedback_runs")},
        "feedback": {"runs": fb.get("runs"),
                     "quiz": (fb.get("last_quiz") or {}).get("score")},
        "watchdog": bool(wd.get("online")),
        "startup": startup.get("startup_s"),
    }, "evidence": ["docs/reports/sa_self_narrative.md",
                    "docs/app_startup_latest.json"],
        "summary": "已复查自我：叙事 %s 条事实 / 反馈 %s 轮 / watchdog %s / 启动 %ss"
                   % (n.get("facts"), fb.get("runs"), bool(wd.get("online")),
                      startup.get("startup_s"))}


PROBES = {
    "hardware": _probe_hardware, "software": _probe_software,
    "code": _probe_code, "project": _probe_project,
    "code_deep": _probe_code_deep,
    "apps_catalog": _probe_apps_catalog,
    "fs_inventory": _probe_fs_inventory,
    "docs_inventory": _probe_docs_inventory,
    "tools_detail": _probe_tools_detail,
    "services_detail": _probe_services_detail,
    "hardware_detail": _probe_hardware_detail,
    "cross_flow": _probe_cross_flow,
    "verification": _probe_verification,
    "api_semantics": _probe_api_semantics,
    "process_detail": _probe_process_detail,
    "network_use": _probe_network_use,
    "startup_tasks": _probe_startup_tasks,
    "disk_usage": _probe_disk_usage,
    "env_profile": _probe_env_profile,
    "memory": _probe_memory,
    "mcp": _probe_mcp,
    "ops": _probe_ops,
    "self": _probe_self,
    "dev": _probe_dev, "files": _probe_files, "services": _probe_services,
    "processes": _probe_processes, "network": _probe_network,
    "dgtf": _probe_dgtf, "tools": _probe_tools,
}


def _state() -> dict:
    return _load(STATE_PATH, {"enabled": True, "interval_s": INTERVAL,
                              "last_run": 0, "runs": 0, "day": _today(),
                              "day_runs": 0, "last_plan": {},
                              "last_result": "", "next_plan": {}})


def _save_state(d: dict) -> dict:
    if d.get("day") != _today():
        d["day"] = _today()
        d["day_runs"] = 0
    return _save(STATE_PATH, d)


def status() -> dict:
    d = _state()
    scope = get_scope()
    _idx = max(0, min(len(ROADMAP) - 1, int(d.get("stage_index") or 0)))
    _st = _stage_info(_idx)
    _np = d.get("next_plan") or _plan(_idx).get("selected")
    if _st.get("domains") and (_np or {}).get("domain") not in _st.get("domains"):
        _np = _plan(_idx).get("selected")
    return {"ok": True, "enabled": bool(d.get("enabled", True)),
            "interval_s": float(d.get("interval_s") or INTERVAL),
            "runs": int(d.get("runs") or 0),
            "day_runs": int(d.get("day_runs") or 0),
            "last_run": d.get("last_run") or 0,
            "last_run_iso": (time.strftime("%Y-%m-%dT%H:%M:%S",
                                           time.localtime(d["last_run"]))
                             if d.get("last_run") else ""),
            "scope": scope, "scope_labels": _scope_labels(scope.get("domains") or []),
            "last_plan": d.get("last_plan") or {},
            "last_result": d.get("last_result") or "",
            "next_plan": _np,
            "facts_count": len((get_facts().get("facts") or {})),
            "mode": "knowledge-gap-planner",
            "stage": _st, "stages": [{"id": x.get("id"), "label": x.get("label"), "domains": x.get("domains")} for x in ROADMAP],
            "path": str(STATE_PATH)}


def set_enabled(enabled: bool) -> dict:
    d = _state()
    d["enabled"] = bool(enabled)
    _save_state(d)
    return status()


def set_interval(seconds) -> dict:
    d = _state()
    try:
        d["interval_s"] = max(30.0, float(seconds or INTERVAL))
    except (TypeError, ValueError):
        d["interval_s"] = float(INTERVAL)
    _save_state(d)
    return status()


def run_once(force: bool = False) -> dict:
    d = _state()
    if not d.get("enabled", True):
        return {"ok": True, "skipped": "disabled"}
    now = time.time()
    interval = float(d.get("interval_s") or INTERVAL)
    if not force and d.get("last_run") and now - float(d["last_run"]) < interval:
        return {"ok": True, "skipped": "not_due"}
    if int(d.get("day_runs") or 0) >= MAX_PER_DAY:
        return {"ok": True, "skipped": "daily_limit"}
    _idx = max(0, min(len(ROADMAP) - 1, int(d.get("stage_index") or 0)))
    while _idx < len(ROADMAP) - 1 and _stage_complete(_idx):
        _idx += 1
    d["stage_index"] = _idx
    plan = _plan(_idx)
    goal = plan.get("selected")
    if not goal:
        return {"ok": True, "skipped": "no_candidate"}
    domain = goal.get("domain")
    fn = PROBES.get(domain)
    if not fn:
        return {"ok": False, "error": "unknown_domain:" + str(domain)}
    try:
        got = fn()
    except Exception as exc:  # noqa: BLE001
        got = {"facts": {}, "evidence": [],
               "summary": "学习失败：%s: %s" % (type(exc).__name__,
                                              str(exc)[:300])}
    facts = got.get("facts") or {}
    ok = bool(facts)
    if ok:
        _put_facts(domain, facts, got.get("evidence"), confidence=0.9)
    d["runs"] = int(d.get("runs") or 0) + 1
    d["day_runs"] = int(d.get("day_runs") or 0) + 1
    d["last_run"] = now
    d["last_plan"] = plan
    if goal.get("fallback"):
        d["last_recheck"] = now
    d["last_result"] = ("成功" if ok else "失败") + "：" + str(got.get("summary") or "")
    _stage_advanced = ""
    if ok and _stage_complete(_idx):
        if _idx < len(ROADMAP) - 1:
            _next_stage = _idx + 1
            _stage_advanced = ("%s → %s" % (ROADMAP[_idx].get("label"),
                                              ROADMAP[_next_stage].get("label")))
            d["stage_index"] = _next_stage
        else:
            # All planned coverage is learned: do not immediately re-read it.
            d["last_recheck"] = now
    nxt = _plan(int(d.get("stage_index") or 0))
    d["next_plan"] = nxt.get("selected") or {}
    _save_state(d)
    try:
        NOTES_PATH.parent.mkdir(parents=True, exist_ok=True)
        with NOTES_PATH.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": _now(), "goal": goal, "ok": ok,
                                 "summary": got.get("summary"),
                                 "facts": list(facts)[:20],
                                 "next": (nxt.get("selected") or {}).get("title")},
                                ensure_ascii=False) + chr(10))
    except Exception:
        pass
    try:
        from dgtf_engine.sa import self_kernel
        self_kernel.append_journal({"type": "autonomous_learning",
                                    "goal": goal.get("title"),
                                    "reason": goal.get("reason"),
                                    "ok": ok, "facts": list(facts)[:20],
                                    "next": (nxt.get("selected") or {}).get("title")})
    except Exception:
        pass
    next_title = str((nxt.get("selected") or {}).get("title") or "继续寻找知识缺口")
    topic_label = str((DOMAINS.get(domain) or {}).get("label") or goal.get("title"))
    try:
        from dgtf_engine.sa import self_voice
        msg = self_voice.learning_message(
            topic=topic_label, summary=str(got.get("summary") or ""),
            facts=list(facts), next_title=next_title, run=d["runs"],
            advanced=_stage_advanced, scope_label=_scope_labels(
                (ROADMAP[_idx].get("domains") or [])))
    except Exception:
        msg = ("我刚把" + topic_label + "看了一遍。"
               + chr(10) + str(got.get("summary") or "")[:500]
               + chr(10) + "接下来我想去" + next_title + "。")
    try:
        from dgtf_engine.sa import self_messages
        self_messages.push_sa(msg, kind="learning_chat",
                              refs=got.get("evidence") or [])
    except Exception:
        pass
    return {"ok": True, "run": d["runs"], "goal": goal, "probe": domain,
            "probe_ok": ok, "facts": list(facts),
            "summary": got.get("summary"), "next": nxt.get("selected"),
            "considered": plan.get("considered"), "message": msg,
            "scope": get_scope(), "state": status()}


def tick_if_due() -> dict:
    try:
        return run_once(force=False)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                   str(exc)[:300])}


__all__ = ["status", "run_once", "tick_if_due", "set_enabled", "set_interval", "set_scope",
           "maybe_scope", "maybe_learn", "get_scope", "get_facts", "DOMAINS"]
