# -*- coding: utf-8 -*-
"""Open-ended backlog generation (P3).

Turns observable project signals into candidate goals instead of waiting for a
human prompt: TODO/FIXME debt, failing gates, missing docs, worktree leftovers.
The output is a backlog file the Policy already reads.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

SKIP = {".git", ".autonomy_worktrees", "__pycache__", "node_modules",
        "dgtf_memory", "logs", "tmp"}


def scan(root=".") -> dict:
    root = Path(root).resolve()
    todo = []
    py_files = 0
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix not in (".py", ".js", ".html", ".md"):
            continue
        if any(part in SKIP for part in p.parts):
            continue
        if p.suffix == ".py":
            py_files += 1
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for m in re.finditer(r"(?i)\b(TODO|FIXME)\b[^\n]{0,120}", text):
            todo.append({"path": str(p.relative_to(root)),
                         "line": text[:m.start()].count("\n") + 1,
                         "text": m.group(0)[:160]})
            if len(todo) >= 40:
                break
        if len(todo) >= 40:
            break
    return {"root": str(root), "py_files": py_files, "todos": todo}


def generate(root=".") -> dict:
    root = Path(root).resolve()
    s = scan(root)
    ideas = []
    if s["todos"]:
        ideas.append({"title": "审查并收敛代码 TODO/FIXME",
                      "objective": "扫描到的 TODO/FIXME 分类为：立即修复/转 issue/"
                                   "删除过时项；先产出审查报告与清单。",
                      "priority": 3,
                      "evidence": len(s["todos"])})
    # Failing gates come from sensors; repeat safe proposals only.
    for name in ("acceptance", "app_selftest", "fast_gate"):
        path = root / "docs" / (name + "_latest.json")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("ok") is False or int(data.get("fail") or 0) > 0:
                ideas.append({"title": "修复失败门禁：" + name,
                              "objective": "读取 " + str(path.relative_to(root))
                                           + "，定位失败项并修复，重新运行该门禁。",
                              "priority": 1})
        except Exception:
            pass
    if not (root / "docs" / "reports" / "autonomy_backlog_scan.md").is_file():
        ideas.append({"title": "生成自主 backlog 扫描报告",
                      "objective": "把 TODO/门禁/性能信号写入 "
                                   "docs/reports/autonomy_backlog_scan.md。",
                      "priority": 4})
    out = {"schema": "meta_dgtf.autonomy.backlog.v1",
           "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "signals": {"py_files": s["py_files"],
                        "todos": len(s["todos"])},
           "goals": ideas[:5]}
    path = root / "dgtf_memory" / "autonomy" / "backlog.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                    encoding="utf-8")
    return out
