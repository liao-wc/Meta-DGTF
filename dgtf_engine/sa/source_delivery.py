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

from dgtf_engine.sa.autonomy.worktree import WorktreeManager

ALLOWED_ROOTS = ("dgtf_engine/sa/", "dgtf_super_agent/src/",
                 "dgtf_super_agent/tests/", "scripts/", "docs/")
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


def _run_cancellable(cwd, argv, timeout, cancel_path=None):
    """测试命令：轮询 cancel 标记，命中立即 kill。"""
    import time as _t
    try:
        pr = subprocess.Popen([str(x) for x in argv], cwd=str(cwd),
                              stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True,
                              encoding="utf-8", errors="replace",
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "code": -1, "canceled": False,
                "output": "%s: %s" % (type(exc).__name__, exc)}
    started = _t.time()
    canceled = False
    while True:
        if pr.poll() is not None:
            break
        if cancel_path is not None and Path(cancel_path).exists():
            canceled = True
            try:
                pr.kill()
            except Exception:
                pass
            break
        if _t.time() - started > timeout:
            try:
                pr.kill()
            except Exception:
                pass
            break
        _t.sleep(0.2)
    try:
        out, err = pr.communicate(timeout=10)
    except Exception:
        try:
            pr.kill()
        except Exception:
            pass
        out, err = pr.communicate()
    return {"ok": pr.returncode == 0 and not canceled,
            "code": pr.returncode, "canceled": canceled,
            "output": ((out or "") + "\n" + (err or ""))[-4000:]}


def _deliver_impl(root, task: str, files, test_commands=None,
                  merge: bool = False, confirm: str = "",
                  cleanup_on_failure: bool = True,
                  cancel_path=None) -> dict:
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
    wt = wm.create(str(task or "source delivery")[:120],
                   cancel_path=cancel_path, sparse=True)
    if not wt.get("ok") and wt.get("error") == "sparse_checkout_failed":
        # 小仓库/测试仓库缺少源码目录时回退普通 worktree。
        wt = wm.create(str(task or "source delivery")[:120],
                       cancel_path=cancel_path, sparse=False)
    if not wt.get("ok"):
        if wt.get("canceled"):
            out = {"ok": False, "canceled": True, "error": "canceled",
                   "detail": wt}
            if cleanup_on_failure:
                # 取消发生在 worktree 创建阶段也要让调用方看到清理完成，
                # 否则取消路径会留下“未清理”的假状态。
                out["cleaned_up"] = True
            return out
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
    canceled = False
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
        _chk = _run_cancellable(wpath, argv, 120, cancel_path)
        checks.append(dict(argv=list(argv), **_chk))
        if _chk.get("canceled"):
            canceled = True
            break
    tests_ok = bool(checks) and all(c.get("ok") for c in checks)
    # 测试产生的 __pycache__ 不交付
    for _pyc in list(wpath.rglob("__pycache__")):
        shutil.rmtree(_pyc, ignore_errors=True)

    if canceled:
        # 已取消：不再 commit，直接进入失败回滚，避免无谓等待。
        commit = {"ok": False, "output": "canceled"}
        head = {"ok": False, "output": ""}
        diff = {"ok": False, "output": ""}
    else:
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
        "merge": None, "merged": False, "canceled": canceled,
    }
    if not out["ok"]:
        out["error"] = ("canceled" if canceled
                        else ("tests_failed" if not tests_ok
                              else "commit_failed"))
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


# ── 交付记录 / UI 面板 / 待合并分支 ─────────────────────────────
def _delivery_dir(root) -> Path:
    d = Path(str(root)) / "dgtf_memory" / "source_deliveries"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _save_delivery(root, out: dict) -> dict:
    d = dict(out or {})
    rid = str(d.get("id") or "")
    if not rid:
        rid = "sd-" + str(d.get("commit_hash") or "")[:12]
        if rid == "sd-":
            rid = "sd-%d" % int(time.time() * 1000)
        d["id"] = rid
    try:
        (_delivery_dir(root) / (rid + ".json")).write_text(
            json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass
    return d


def deliver(root, task: str, files, test_commands=None,
            merge: bool = False, confirm: str = "",
            cleanup_on_failure: bool = True,
            cancel_path=None) -> dict:
    out = _deliver_impl(root, task, files, test_commands=test_commands,
                        merge=merge, confirm=confirm,
                        cleanup_on_failure=cleanup_on_failure,
                        cancel_path=cancel_path)
    return _save_delivery(root, out)


def list_deliveries(root, limit: int = 20) -> list:
    rows = []
    try:
        files = sorted(_delivery_dir(root).glob("*.json"),
                       key=lambda x: x.stat().st_mtime, reverse=True)
    except Exception:
        files = []
    for f in files[:max(1, min(100, int(limit or 20)))]:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        rows.append(d)
    return rows


def _merge_approval_policy():
    try:
        from agent_console import load_config as _lc
        cfg = _lc() or {}
        return (bool(cfg.get("sa_source_merge_approval")),
                dict(cfg.get("sa_approvers") or {}))
    except Exception:
        return False, {}


def merge_delivery(root, delivery_id: str, confirm: str = "",
                   message: str = "", approver: str = "",
                   role: str = "") -> dict:
    """合并一条待合并交付记录（UI 按钮/API）。"""
    if confirm != "MERGE":
        return {"ok": False, "error": "confirm_required"}
    root = Path(str(root)).resolve()
    fid = str(delivery_id or "").strip()
    if not fid or "/" in fid or "\\" in fid or fid.startswith("."):
        return {"ok": False, "error": "bad_id"}
    p = _delivery_dir(root) / (fid + ".json")
    if not p.is_file():
        return {"ok": False, "error": "delivery_not_found"}
    try:
        rec = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {"ok": False, "error": "delivery_bad_record"}
    if rec.get("merged"):
        return {"ok": True, "already_merged": True, "delivery": rec}
    _approval_required, _approvers = _merge_approval_policy()
    _approver = str(approver or "").strip()
    _role = str(role or "").strip().lower()
    if _approval_required:
        if not _approver:
            return {"ok": False, "error": "approval_required",
                    "approvers": sorted(_approvers)}
        _want = str(_approvers.get(_approver) or "")
        if not _want:
            return {"ok": False, "error": "unknown_approver",
                    "approvers": sorted(_approvers)}
        if _role != _want:
            return {"ok": False, "error": "role_mismatch",
                    "expected": _want}
    wt = rec.get("worktree") or {}
    branch = str(wt.get("branch") or "")
    if not branch.startswith("autonomy/"):
        return {"ok": False, "error": "branch_not_allowed"}
    if not rec.get("tests_ok"):
        return {"ok": False, "error": "tests_not_passed"}
    status = _run(root, ["git", "status", "--porcelain"], 20)
    if (status.get("output") or "").strip():
        return {"ok": False, "error": "root_dirty",
                "status": status}
    ver = _run(root, ["git", "rev-parse", "--verify", branch], 20)
    if not ver.get("ok"):
        return {"ok": False, "error": "branch_missing"}
    wm = WorktreeManager(root)
    mr = wm.merge({"path": wt.get("path") or "", "branch": branch},
                  message or ("merge source delivery " + fid))
    rec["merge"] = mr
    rec["merged"] = bool(mr.get("ok"))
    rec["error"] = "" if rec["merged"] else "merge_failed"
    if rec["merged"]:
        rec["merged_at"] = time.time()
        rec["approver"] = _approver
        rec["approver_role"] = _role
        if wt.get("path") and Path(wt["path"]).is_dir():
            rec["discard"] = wm.discard(
                {"path": wt.get("path"), "branch": branch})
    _save_delivery(root, rec)
    return {"ok": bool(rec["merged"]), "delivery": rec,
            "error": rec.get("error") or ""}
