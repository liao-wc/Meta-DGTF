# -*- coding: utf-8 -*-
"""受控源码交付：独立 worktree 改源码 → 跑测试 → 提交 → 可选合并。

安全边界：
- 只允许写入源码/测试/脚本/文档目录；
- 拒绝绝对路径、.. 穿越、超大文件；
- 测试命令只允许 python/py/git，无 shell；
- merge 前要求主工作区干净，且测试通过。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from .autonomy.worktree import WorktreeManager

ALLOWED_ROOTS = ("dgtf_super_agent/src/", "dgtf_super_agent/tests/",
                 "scripts/", "docs/")
ALLOWED_EXTS = (".py", ".js", ".md", ".json", ".txt")
MAX_FILE = 512 * 1024
CMD_ALLOW = ("python", "pythonw", "py", "git")


def _safe_rel(rel: str) -> tuple[bool, str]:
    s = str(rel or "").replace("\\", "/").strip().lstrip("/")
    if not s:
        return False, "path_required"
    parts = s.split("/")
    if any(p in ("", ".", "..") for p in parts):
        return False, "path_traversal"
    norm = "/".join(parts)
    if not norm.startswith(ALLOWED_ROOTS):
        return False, "path_not_allowed"
    if not norm.endswith(ALLOWED_EXTS):
        return False, "ext_not_allowed"
    return True, norm


def _run(cwd, argv, timeout=180):
    try:
        p = subprocess.run([str(x) for x in argv], cwd=str(cwd),
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
        return {"ok": p.returncode == 0, "code": p.returncode,
                "output": ((p.stdout or "") + "\n" + (p.stderr or ""))[-4000:]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "code": -1,
                "output": "%s: %s" % (type(exc).__name__, exc)}


def deliver(root, task: str, files, test_commands=None,
            merge: bool = False, confirm: str = "",
            cleanup_on_failure: bool = True) -> dict:
    root = Path(root).resolve()
    if confirm != "DELIVER":
        return {"ok": False, "error": "confirm_required"}
    if not isinstance(files, (list, tuple)) or not files:
        return {"ok": False, "error": "files_required"}
    checks = []
    clean = []
    for f in files:
        if not isinstance(f, dict):
            return {"ok": False, "error": "bad_file_item"}
        ok, rel = _safe_rel(f.get("path"))
        if not ok:
            return {"ok": False, "error": rel, "path": f.get("path")}
        content = f.get("content")
        if not isinstance(content, str):
            return {"ok": False, "error": "content_required", "path": rel}
        if len(content.encode("utf-8")) > MAX_FILE:
            return {"ok": False, "error": "file_too_large", "path": rel}
        clean.append((rel, content))
    tests = list(test_commands or [])
    # worktree 必须放在仓库外：否则主工作区会多出未跟踪目录，merge 前被判 dirty。
    _base = tempfile.mkdtemp(prefix="sa_deliver_")
    wm = WorktreeManager(root, base_dir=_base)
    wt = wm.create(str(task or "source delivery")[:120])
    if not wt.get("ok"):
        return {"ok": False, "error": "worktree_create_failed", "detail": wt}
    wpath = Path(wt["path"])
    for rel, content in clean:
        target = (wpath / rel).resolve()
        try:
            target.relative_to(wpath)
        except Exception:
            wm.discard(wt)
            return {"ok": False, "error": "resolved_outside_worktree"}
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    if not tests:
        py = [rel for rel, _ in clean if rel.endswith(".py")]
        if py:
            tests = [[__import__("sys").executable, "-m", "py_compile"] + py]
    for argv in tests:
        if not isinstance(argv, (list, tuple)) or not argv:
            checks.append({"ok": False, "argv": argv, "output": "bad_command"})
            continue
        prog = Path(str(argv[0])).name.lower().replace(".exe", "")
        if prog not in CMD_ALLOW:
            checks.append({"ok": False, "argv": argv, "output": "command_not_allowed"})
            continue
        if any((";" in str(x) or "|" in str(x) or ">" in str(x)
                or "&&" in str(x) or ".." in str(x)) for x in argv[1:]):
            checks.append({"ok": False, "argv": argv, "output": "command_unsafe"})
            continue
        checks.append(dict(argv=list(argv), **_run(wpath, argv)))
    tests_ok = bool(checks) and all(c.get("ok") for c in checks)
    # 测试产生的 __pycache__ 不交付
    for _pyc in list(wpath.rglob("__pycache__")):
        shutil.rmtree(_pyc, ignore_errors=True)

    commit = wm.commit(wt, "source delivery: " + str(task or "")[:100])
    head = _run(wpath, ["git", "rev-parse", "HEAD"], 20)
    diff = _run(wpath, ["git", "show", "--stat", "--oneline", "HEAD"], 30)
    out = {
        "ok": bool(commit.get("ok") and tests_ok),
        "schema": "dgtf.sa.source_delivery.v1",
        "ts": time.time(), "task": str(task or "")[:300],
        "files": [rel for rel, _ in clean],
        "tests": checks, "tests_ok": tests_ok,
        "diff": (diff.get("output") or "")[-4000:],
        "worktree": {"path": str(wpath), "branch": wt.get("branch"),
                     "id": wt.get("id")},
        "commit": commit,
        "commit_hash": (head.get("output") or "").strip() if head.get("ok") else "",
        "merge": None, "merged": False,
    }
    if not out["ok"]:
        out["error"] = "tests_failed" if not tests_ok else "commit_failed"
        out["detail"] = commit.get("output") if not commit.get("ok") else ""
        if cleanup_on_failure:
            # 失败自动回滚：删 worktree + 分支，避免残留半成品源码树。
            out["discard"] = wm.discard(wt)
            out["cleaned_up"] = True
        return out
    if merge:
        status = _run(root, ["git", "status", "--porcelain"], 20)
        if (status.get("output") or "").strip():
            out["merge"] = {"ok": False, "error": "root_dirty",
                            "status": status}
            out["error"] = "root_dirty"
            return out
        mr = wm.merge(wt, "merge source delivery: " + str(task or "")[:80])
        out["merge"] = mr
        out["merged"] = bool(mr.get("ok"))
        if not out["merged"]:
            out["error"] = "merge_failed"
            return out
        out["discard"] = wm.discard(wt)
    return out
