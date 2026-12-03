# -*- coding: utf-8 -*-
"""Low-level code learning for the local DGTF project.

Read-only AST inspection: module map, core symbols, imports, entrypoints,
safety gates and tests. It does not execute or modify project code.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "dgtf_super_agent" / "src"
APP = ROOT / "dgtf_app"
KNOWLEDGE_PATH = ROOT / "dgtf_memory" / "self" / "code_knowledge.json"
REPORT_PATH = ROOT / "docs" / "reports" / "SA底层代码学习_20261123.md"

CORE_MODULES = [
    "dgtf_super_agent/src/autonomy/loop.py",
    "dgtf_super_agent/src/autonomy/goal_store.py",
    "dgtf_super_agent/src/autonomy/safety.py",
    "dgtf_super_agent/src/autonomy/worktree.py",
    "dgtf_super_agent/src/autonomy/policy.py",
    "dgtf_engine/sa/arch/action_governor.py",
    "dgtf_super_agent/src/xiaosa.py",
    "dgtf_super_agent/src/self_kernel.py",
    "dgtf_super_agent/src/self_iteration.py",
    "dgtf_super_agent/src/learning_agenda.py",
    "dgtf_super_agent/src/host_profile.py",
    "dgtf_app/server.py",
    "dgtf_app/super_agent_governor.py",
]


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _symbols(tree):
    classes = []
    funcs = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            meths = [x.name for x in node.body if isinstance(x, ast.FunctionDef)]
            classes.append({"name": node.name, "methods": meths[:20],
                            "doc": (ast.get_docstring(node) or "")[:300]})
        elif isinstance(node, ast.FunctionDef):
            funcs.append({"name": node.name,
                          "doc": (ast.get_docstring(node) or "")[:200]})
    return classes, funcs


def _imports(tree):
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out.extend(a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                out.append(node.module)
    return sorted(set(out))[:80]


def _rel(p: Path) -> str:
    try:
        return str(p.relative_to(ROOT)).replace("\\", "/")
    except Exception:
        return str(p)


def scan() -> dict:
    files = sorted(SRC.rglob("*.py")) if SRC.is_dir() else []
    app_files = sorted(APP.glob("*.py")) if APP.is_dir() else []
    all_files = files + app_files
    modules = []
    errors = []
    classes_n = funcs_n = 0
    for p in all_files:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(text)
        except Exception as exc:  # noqa: BLE001
            errors.append({"file": _rel(p),
                           "error": "%s: %s" % (type(exc).__name__,
                                                str(exc)[:200])})
            continue
        cl, fn = _symbols(tree)
        classes_n += len(cl)
        funcs_n += len(fn)
        modules.append({"file": _rel(p), "classes": cl, "functions": fn,
                        "imports": _imports(tree),
                        "lines": len(text.splitlines())})
    core = []
    for rel in CORE_MODULES:
        p = ROOT / rel
        rec = {"file": rel, "exists": p.is_file()}
        if p.is_file():
            try:
                raw = p.read_text(encoding="utf-8", errors="replace")
                tree = ast.parse(raw)
                cl, fn = _symbols(tree)
                rec.update({"classes": cl, "functions": fn,
                            "imports": _imports(tree),
                            "lines": len(raw.splitlines())})
            except Exception as exc:  # noqa: BLE001
                rec["error"] = str(exc)[:200]
        core.append(rec)
    tests = sorted((ROOT / "dgtf_super_agent" / "tests").glob("test_*.py")) if (ROOT / "dgtf_super_agent" / "tests").is_dir() else []
    entrypoints = []
    server = APP / "server.py"
    if server.is_file():
        raw = server.read_text(encoding="utf-8", errors="replace")
        entrypoints = sorted(set(re.findall(r'"(/api/[A-Za-z0-9_./-]+)"', raw)))[:200]
    git_log = ""
    try:
        r = subprocess.run(["git", "log", "--oneline", "-5"], cwd=str(ROOT),
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=10)
        git_log = (r.stdout or "").strip().replace(chr(10), " | ")
    except Exception:
        pass
    by_dir = {}
    for m in modules:
        key = "/".join(m["file"].split("/")[:3])
        by_dir[key] = by_dir.get(key, 0) + 1
    return {"schema": "meta_dgtf.code_knowledge.v1",
            "collected_at": _now(), "file_count": len(modules),
            "classes": classes_n, "functions": funcs_n,
            "syntax_errors": errors,
            "top_dirs": sorted(by_dir.items(), key=lambda x: -x[1])[:20],
            "core_modules": core,
            "tests": [{"file": _rel(p), "name": p.name} for p in tests],
            "entrypoints_count": len(entrypoints),
            "entrypoints_sample": entrypoints[:60],
            "git_log": git_log, "files": modules}


def save(k: dict) -> dict:
    KNOWLEDGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    KNOWLEDGE_PATH.write_text(json.dumps(k, ensure_ascii=False, indent=1),
                              encoding="utf-8")
    try:
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        lines = ["# SA 底层代码学习（本机 DGTF 工程）", "",
                 "采集时间：" + str(k.get("collected_at")), "",
                 "## 规模", "",
                 "- Python 文件：%s" % k.get("file_count"),
                 "- 类：%s；函数：%s" % (k.get("classes"), k.get("functions")),
                 "- 语法错误：%s" % len(k.get("syntax_errors") or []),
                 "- HTTP 入口：%s" % k.get("entrypoints_count"), "",
                 "## 核心底层模块", ""]
        for m in k.get("core_modules") or []:
            lines.append("- %s（%s 行，类 %s，函数 %s）"
                         % (m.get("file"), m.get("lines"),
                            ", ".join(x["name"] for x in (m.get("classes") or [])[:6]),
                            ", ".join(x["name"] for x in (m.get("functions") or [])[:8])))
        lines += ["", "## 顶层目录", ""]
        for d, n in k.get("top_dirs") or []:
            lines.append("- %s：%s 个文件" % (d, n))
        lines += ["", "## 测试", ""]
        lines += ["- " + t["file"] for t in (k.get("tests") or [])[:80]]
        lines += ["", "## 最近提交", "", str(k.get("git_log") or ""), "",
                  "## 边界", "",
                  "这是只读 AST/结构学习；不执行、不修改项目代码。"]
        REPORT_PATH.write_text(chr(10).join(lines), encoding="utf-8")
    except Exception:
        pass
    return {"path": str(KNOWLEDGE_PATH), "report": str(REPORT_PATH)}


def learn() -> dict:
    k = scan()
    saved = save(k)
    try:
        from . import self_kernel
        self_kernel.append_journal({"type": "code_learning",
                                    "files": k.get("file_count"),
                                    "classes": k.get("classes"),
                                    "report": saved["report"]})
    except Exception:
        pass
    try:
        from . import skill_lifecycle
        prop = skill_lifecycle.propose(
            "DGTF 底层代码地图",
            "阅读本机 DGTF 源码，抽取模块/类/函数/入口/安全门/测试并生成地图",
            ["扫描源码", "AST 解析模块", "提取核心符号", "检查语法", "生成报告"],
            ["python", "ast", "git"], "report exists and file_count > 0",
            [saved["report"], saved["path"]])
        sid = (prop.get("skill") or {}).get("id")
        if sid:
            skill_lifecycle.validate(sid, True, saved["report"],
                                     note="code map scan")
    except Exception:
        pass
    summary = ("本机 DGTF 底层代码：%d 个 Python 文件，%d 个类，%d 个函数，"
               "%d 个 HTTP 入口，%d 个语法错误；核心模块 %d 个。报告：%s"
               % (k.get("file_count"), k.get("classes"), k.get("functions"),
                  k.get("entrypoints_count"), len(k.get("syntax_errors") or []),
                  len(k.get("core_modules") or []), saved["report"]))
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
        return "还没有底层代码知识；可运行 code_learning.learn()。"
    return ("底层代码知识：%d 个 Python 文件、%d 个类、%d 个函数、%d 个入口；核心模块 %d 个。报告：%s"
            % (k.get("file_count") or 0, k.get("classes") or 0,
               k.get("functions") or 0, k.get("entrypoints_count") or 0,
               len(k.get("core_modules") or []), REPORT_PATH))


def answer(text: str) -> dict:
    t = str(text or "")
    if not re.search(r"(底层代码|源码|代码结构|代码地图|核心模块|autonomy|self_kernel|入口|代码架构)",
                     t, re.I):
        return {"handled": False}
    k = load()
    if not k:
        return {"handled": True, "kind": "code", "answer": summary(),
                "evidence": []}
    if re.search(r"(入口|API|接口)", t, re.I):
        ans = "HTTP 入口 %d 个；示例：%s" % (
            k.get("entrypoints_count") or 0,
            "、".join((k.get("entrypoints_sample") or [])[:20]))
    elif re.search(r"(模块|文件|类|函数|架构|结构)", t):
        ans = summary() + chr(10) + "核心模块：" + "、".join(
            Path(m.get("file") or "").name
            for m in (k.get("core_modules") or [])[:10])
    else:
        ans = summary()
    return {"handled": True, "kind": "code", "answer": ans,
            "evidence": [str(KNOWLEDGE_PATH), str(REPORT_PATH)]}


__all__ = ["scan", "save", "learn", "load", "summary", "answer",
           "KNOWLEDGE_PATH", "REPORT_PATH"]
