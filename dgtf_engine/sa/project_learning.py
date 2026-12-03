# -*- coding: utf-8 -*-
"""Project-level learning: build a whole-project map before low-level code.

Read-only: docs, source tree, API route strings, tests and evidence inventory.
"""
from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
REPORTS = DOCS / "reports"
SRC = ROOT / "dgtf_super_agent" / "src"
APP = ROOT / "dgtf_app"
KNOWLEDGE_PATH = ROOT / "dgtf_memory" / "self" / "project_knowledge.json"
REPORT_PATH = ROOT / "docs" / "reports" / "SA项目全貌学习_20261123.md"


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _read(p: Path, n: int = 200000) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")[:n]
    except Exception:
        return ""


def scan() -> dict:
    readme = _read(ROOT / "README.md", 100000)
    snapshot = _read(DOCS / "项目状态快照_20261116.md", 50000)
    releases = sorted(DOCS.glob("releases/app-V*.md"))
    recent_releases = [{"file": str(p.relative_to(ROOT)), "title": _read(p, 5000).splitlines()[0] if _read(p, 5000).strip() else p.name}
                       for p in releases[-10:]]
    py_files = sorted(SRC.rglob("*.py")) if SRC.is_dir() else []
    app_files = sorted(APP.glob("*.py")) if APP.is_dir() else []
    modules = [str(p.relative_to(ROOT)).replace("\\", "/") for p in py_files + app_files]
    top_dirs = {}
    for m in modules:
        key = "/".join(m.split("/")[:3])
        top_dirs[key] = top_dirs.get(key, 0) + 1
    server = _read(APP / "server.py", 2000000)
    routes = sorted(set(re.findall(r'"(/api/[A-Za-z0-9_./-]+)"', server)))
    prefixes = {}
    for r in routes:
        key = "/".join(r.split("/")[:4])
        prefixes[key] = prefixes.get(key, 0) + 1
    tests = sorted((ROOT / "dgtf_super_agent" / "tests").glob("test_*.py")) if (ROOT / "dgtf_super_agent" / "tests").is_dir() else []
    reports = sorted(REPORTS.glob("*.json")) if REPORTS.is_dir() else []
    docs = sorted(DOCS.glob("*.md"))
    feature_lines = [x.strip() for x in readme.splitlines()
                     if x.strip().startswith(("-", "*")) and len(x.strip()) > 8]
    limitations = []
    for p in (ROOT / "README.md", DOCS / "项目状态快照_20261116.md"):
        txt = _read(p, 100000)
        for line in txt.splitlines():
            if re.search(r"(边界|限制|不能|尚未|未完成|已知限制)", line):
                limitations.append(line.strip()[:300])
    git_log = ""
    try:
        r = subprocess.run(["git", "log", "--oneline", "-5"], cwd=str(ROOT),
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=10)
        git_log = (r.stdout or "").strip().replace(chr(10), " | ")
    except Exception:
        pass
    return {"schema": "meta_dgtf.project_knowledge.v1", "collected_at": _now(),
            "overview": {"readme_chars": len(readme), "snapshot_chars": len(snapshot),
                         "app_releases": len(releases), "latest_release": recent_releases[-1] if recent_releases else {}},
            "architecture": {"python_files": len(modules), "top_dirs": sorted(top_dirs.items(), key=lambda x: -x[1])[:20],
                              "source_modules": modules[:500]},
            "features": feature_lines[:80],
            "api_map": {"count": len(routes), "prefixes": sorted(prefixes.items(), key=lambda x: -x[1])[:30],
                        "sample": routes[:80]},
            "workflows": ["自主循环 + 目标恢复", "Self Kernel + 自指问答", "技能生命周期",
                           "受控自我迭代 worktree/审批/合并/回滚", "自主学习知识缺口规划",
                           "数字身体 D 盘依赖/预算", "App 配置/UI/验收门禁"],
            "tests": {"files": [str(p.relative_to(ROOT)).replace("\\", "/") for p in tests],
                       "count": len(tests)},
            "evidence": {"reports": len(reports), "docs": len(docs),
                          "latest_reports": [str(p.name) for p in reports[-15:]]},
            "limitations": list(dict.fromkeys(limitations))[:40],
            "docs_index": [str(p.relative_to(ROOT)).replace("\\", "/") for p in docs[:120]],
            "git_log": git_log}


def save(k: dict) -> dict:
    KNOWLEDGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    KNOWLEDGE_PATH.write_text(json.dumps(k, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        lines = ["# SA 项目全貌学习（本机 DGTF 工程）", "",
                 "采集时间：" + str(k.get("collected_at")), "",
                 "## 项目规模", "",
                 "- Python 文件：%s" % ((k.get("architecture") or {}).get("python_files")),
                 "- 文档：%s；报告：%s" % ((k.get("evidence") or {}).get("docs"), (k.get("evidence") or {}).get("reports")),
                 "- HTTP 入口：%s" % ((k.get("api_map") or {}).get("count")),
                 "- 测试：%s" % ((k.get("tests") or {}).get("count")), "",
                 "## 核心工作流", ""]
        lines += ["- " + x for x in (k.get("workflows") or [])]
        lines += ["", "## 特性/能力线索", ""]
        lines += ["- " + x[:240] for x in (k.get("features") or [])[:40]]
        lines += ["", "## API 前缀", ""]
        lines += ["- %s：%s" % (d, n) for d, n in (k.get("api_map") or {}).get("prefixes") or []]
        lines += ["", "## 已知边界", ""]
        lines += ["- " + x for x in (k.get("limitations") or [])[:30]]
        lines += ["", "## 最近提交", "", str(k.get("git_log") or ""), "",
                  "边界：这是项目级结构/文档/入口盘点；代码语义在下一阶段学习。"]
        REPORT_PATH.write_text(chr(10).join(lines), encoding="utf-8")
    except Exception:
        pass
    return {"path": str(KNOWLEDGE_PATH), "report": str(REPORT_PATH)}


def learn() -> dict:
    k = scan()
    saved = save(k)
    try:
        from dgtf_super_agent.src import self_kernel
        self_kernel.append_journal({"type": "project_learning",
                                    "files": (k.get("architecture") or {}).get("python_files"),
                                    "api": (k.get("api_map") or {}).get("count"),
                                    "report": saved["report"]})
    except Exception:
        pass
    try:
        from dgtf_engine.sa import skill_lifecycle
        prop = skill_lifecycle.propose(
            "DGTF 项目全貌地图",
            "盘点项目文档/模块/API/测试/工作流/边界，形成项目级认知",
            ["读取文档", "扫描源码树", "分类 API", "盘点测试与证据", "生成项目报告"],
            ["python", "ast", "git"], "report exists and api_count > 0",
            [saved["report"], saved["path"]])
        sid = (prop.get("skill") or {}).get("id")
        if sid:
            skill_lifecycle.validate(sid, True, saved["report"], note="project map scan")
    except Exception:
        pass
    summary = ("项目全貌：%d 个 Python 文件、%d 个文档、%d 份报告、%d 个 HTTP 入口、%d 个测试；报告：%s"
               % ((k.get("architecture") or {}).get("python_files") or 0,
                  (k.get("evidence") or {}).get("docs") or 0,
                  (k.get("evidence") or {}).get("reports") or 0,
                  (k.get("api_map") or {}).get("count") or 0,
                  (k.get("tests") or {}).get("count") or 0,
                  saved["report"]))
    return {"ok": True, "summary": summary, "knowledge": k,
            "path": saved["path"], "report": saved["report"]}


def load() -> dict:
    try:
        return json.loads(KNOWLEDGE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def summary() -> str:
    k = load()
    if not k:
        return "还没有项目全貌知识。"
    return ("项目全貌：%d 个 Python 文件、%d 个文档、%d 份报告、%d 个 HTTP 入口、%d 个测试；工作流 %d 个。"
            % ((k.get("architecture") or {}).get("python_files") or 0,
               (k.get("evidence") or {}).get("docs") or 0,
               (k.get("evidence") or {}).get("reports") or 0,
               (k.get("api_map") or {}).get("count") or 0,
               (k.get("tests") or {}).get("count") or 0,
               len(k.get("workflows") or [])))


def answer(text: str) -> dict:
    t = str(text or "")
    if not re.search(r"(项目全貌|项目结构|这个项目|项目学|项目地图|项目架构|项目能力|项目边界)", t):
        return {"handled": False}
    k = load()
    if not k:
        return {"handled": True, "kind": "project", "answer": summary(), "evidence": []}
    ans = summary() + chr(10) + "核心工作流：" + "、".join((k.get("workflows") or [])[:8])
    return {"handled": True, "kind": "project", "answer": ans,
            "evidence": [str(KNOWLEDGE_PATH), str(REPORT_PATH)]}


__all__ = ["scan", "save", "learn", "load", "summary", "answer",
           "KNOWLEDGE_PATH", "REPORT_PATH"]
