# -*- coding: utf-8 -*-
"""Controlled self-iteration: worktree -> tests -> human approval -> merge/rollback.

Main-branch merge is never automatic. A change lives in an isolated git
worktree, must pass compile/tests, then creates an approval request. Only an
explicit approval merges it; failures and rejects discard the worktree.
"""
from __future__ import annotations

import json
import os
import posixpath
import re
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

from dgtf_engine.sa.autonomy.safety import ApprovalStore
from dgtf_engine.sa.autonomy.worktree import WorktreeManager

ROOT = Path(__file__).resolve().parents[2]
ITER_DIR = ROOT / "dgtf_memory" / "self" / "iterations"
NO_WINDOW = 0x08000000 if sys.platform.startswith("win") else 0
PROTECTED = ("dgtf_engine/sa/autonomy/safety.py",
             "dgtf_engine/sa/autonomy/approval",
             "dgtf_engine/sa/autonomy/worktree.py",
             "dgtf_engine/sa/self_iteration.py",
             "dgtf_engine/sa/self_budget.py",
             "dgtf_memory/.access_token", ".env")
_LOCK = threading.RLock()


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _push_feedback(text: str, kind: str = "self_iteration", refs=None) -> None:
    """所有自我迭代反馈统一进入 SA 发给用户的消息框。"""
    try:
        from dgtf_engine.sa import self_messages
        self_messages.push_sa(str(text or "")[:4000], kind=kind,
                              refs=refs or [])
    except Exception:  # noqa: BLE001
        pass


def _ensure(root: Path) -> Path:
    d = Path(root) / "dgtf_memory" / "self" / "iterations"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _path(root: Path, iid: str) -> Path:
    sid = re.sub(r"[^A-Za-z0-9_.-]", "_", str(iid or ""))
    return _ensure(Path(root)) / (sid + ".json")


def _load(root: Path, iid: str) -> dict:
    try:
        return json.loads(_path(Path(root), iid).read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(root: Path, rec: dict) -> dict:
    rec["updated"] = _now()
    p = _path(Path(root), str(rec.get("id") or ""))
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(str(tmp), str(p))
    return rec


def _run(root: Path, cmd: str, timeout=300) -> dict:
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=str(root), shell=True,
                           capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout,
                           creationflags=NO_WINDOW)
        return {"ok": r.returncode == 0, "code": r.returncode,
                "output": ((r.stdout or "") + chr(10) + (r.stderr or ""))[-6000:],
                "elapsed_s": round(time.time() - t0, 1)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "code": -1,
                "output": "%s: %s" % (type(exc).__name__, str(exc)[:400]),
                "elapsed_s": round(time.time() - t0, 1)}


def _safe_rel(rel: str) -> str:
    raw = str(rel or "").replace("\\", "/").strip()
    # ★ [SA V0.16.20] 规范化后再做保护前缀校验：原实现用未规范化字符串
    #   startswith(PROTECTED)，可被 "./"、"//"、Windows 大小写绕过，
    #   从而让自我迭代改写审批/安全门自身。
    if not raw or raw.startswith("/") or re.match(r"^[A-Za-z]:", raw):
        raise ValueError("bad_path")
    s = posixpath.normpath(raw)
    parts = [p for p in s.split("/") if p]
    if not s or s in (".", "..") or s.startswith("../") or ".." in parts:
        raise ValueError("bad_path")
    if any(p in (".git", ".env", ".access_token") for p in parts):
        raise ValueError("protected_path:" + s)
    _low = s.lower()
    if any(_low.startswith(str(x).lower().rstrip("/")) for x in PROTECTED):
        raise ValueError("protected_path:" + s)
    return s


def _apply_change(work: Path, ch: dict) -> dict:
    rel = _safe_rel(str(ch.get("file") or ""))
    target = (work / rel).resolve()
    if work.resolve() not in target.parents and target != work.resolve():
        raise ValueError("path_outside_worktree")
    target.parent.mkdir(parents=True, exist_ok=True)
    old = ch.get("old")
    new = ch.get("new")
    content = ch.get("content")
    if old is not None:
        if not target.is_file():
            raise ValueError("file_missing:" + rel)
        raw = target.read_text(encoding="utf-8", errors="replace")
        old = str(old)
        if old not in raw:
            raise ValueError("old_text_missing:" + rel)
        target.write_text(raw.replace(old, str(new or ""), 1), encoding="utf-8")
        return {"file": rel, "mode": "replace"}
    if content is not None:
        target.write_text(str(content), encoding="utf-8")
        return {"file": rel, "mode": "create_or_write"}
    raise ValueError("change_needs_old_or_content")


def propose(root=None, hypothesis: str = "", changes=None,
            test_cmd: str = "", label: str = "") -> dict:
    root = Path(root or ROOT).resolve()
    changes = list(changes or [])
    if not changes:
        return {"ok": False, "error": "changes_required"}
    hypothesis = str(hypothesis or "self iteration")[:500]
    # gitignore 路径不会被 worktree commit 收录，提前明确拒绝。
    for _ch in changes:
        _rel = str((_ch or {}).get("file") or "").replace("\\", "/")
        if not _rel:
            continue
        try:
            _ig = subprocess.run(
                ["git", "check-ignore", "-q", "--", _rel],
                cwd=str(root), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=20)
            if _ig.returncode == 0:
                return {"ok": False, "error": "path_ignored",
                        "file": _rel,
                        "hint": "自迭代只能改被 git 跟踪/可提交的路径"}
        except Exception:  # noqa: BLE001
            pass
    try:
        from dgtf_engine.sa.self_budget import consume as _budget_consume
        _b = _budget_consume("self_iterations", 1, root)
        if not _b.get("ok"):
            return {"ok": False, "error": "budget_exceeded", "budget": _b}
    except Exception:
        pass
    iid = "iter-" + time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    manager = WorktreeManager(root)
    _paths = [str(x.get("file") or "") for x in changes if x.get("file")]
    wt = manager.create("self-iteration:" + hypothesis[:100],
                        sparse=bool(_paths), paths=_paths)
    if not wt.get("ok"):
        rec = {"id": iid, "hypothesis": hypothesis, "status": "failed",
               "error": "worktree_failed:" + str(wt.get("error") or ""),
               "created": _now(), "changes": changes}
        _save(root, rec)
        return {"ok": False, "error": rec["error"], "iteration": rec}
    work = Path(wt["path"])
    applied = []
    try:
        for ch in changes:
            applied.append(_apply_change(work, ch))
    except Exception as exc:  # noqa: BLE001
        manager.discard(wt)
        rec = {"id": iid, "hypothesis": hypothesis, "status": "failed",
               "error": "apply_failed:%s: %s" % (type(exc).__name__, str(exc)[:300]),
               "created": _now(), "changes": changes, "applied": applied}
        _save(root, rec)
        return {"ok": False, "error": rec["error"], "iteration": rec}
    checks = []
    py_files = [x.get("file") for x in changes
                if str(x.get("file") or "").endswith(".py")]
    for rel in py_files:
        checks.append(_run(work, "%s -m py_compile %s" % (
            sys.executable, rel), timeout=60))
    if test_cmd:
        checks.append(_run(work, str(test_cmd), timeout=300))
    checks_ok = all(x.get("ok") for x in checks)
    if not checks_ok:
        manager.discard(wt)
        rec = {"id": iid, "hypothesis": hypothesis, "status": "failed",
               "error": "tests_failed", "created": _now(), "changes": changes,
               "applied": applied, "checks": checks, "worktree": wt}
        _save(root, rec)
        return {"ok": False, "error": "tests_failed", "iteration": rec}
    commit = manager.commit(wt, "self-iteration: " + hypothesis[:100])
    if not commit.get("ok"):
        manager.discard(wt)
        rec = {"id": iid, "hypothesis": hypothesis, "status": "failed",
               "error": "commit_failed", "created": _now(), "changes": changes,
               "applied": applied, "checks": checks, "worktree": wt}
        _save(root, rec)
        return {"ok": False, "error": "commit_failed", "iteration": rec}
    approval = ApprovalStore(root).request(
        {"id": iid, "title": "自我迭代: " + hypothesis[:120]},
        {"command": "merge worktree " + str(wt.get("branch") or ""),
         "task": hypothesis})
    rec = {"id": iid, "hypothesis": hypothesis, "status": "pending_approval",
           "created": _now(), "changes": changes, "applied": applied,
           "checks": checks, "worktree": wt, "commit": commit,
           "approval_id": approval.get("approval_id", ""),
           "main_head_before": manager.head(), "label": str(label or "")[:100]}
    _save(root, rec)
    _push_feedback("小SA 提出了一个自我迭代候选，已通过测试并等待你批准："
                   + hypothesis[:200] + "（" + iid + "）",
                   refs=[iid, "pending_approval"])
    try:
        from dgtf_engine.sa import self_kernel
        self_kernel.append_journal({"type": "self_iteration",
                                    "iteration_id": iid,
                                    "status": "pending_approval",
                                    "hypothesis": hypothesis[:300],
                                    "approval_id": rec["approval_id"]})
    except Exception:
        pass
    return {"ok": True, "iteration": rec, "approval": approval}


def decide(root=None, iteration_id: str = "", approve: bool = False,
           decided_by: str = "human") -> dict:
    """人工审批入口；同一迭代的 approve/reject 串行化（线程级 CAS 替代）。"""
    with _LOCK:
        return _decide_locked(root=root, iteration_id=iteration_id,
                              approve=approve, decided_by=decided_by)


def _decide_locked(root=None, iteration_id: str = "", approve: bool = False,
                   decided_by: str = "human") -> dict:
    root = Path(root or ROOT).resolve()
    rec = _load(root, iteration_id)
    if not rec:
        return {"ok": False, "error": "iteration_not_found"}
    if rec.get("status") != "pending_approval":
        return {"ok": False, "error": "iteration_not_pending", "status": rec.get("status")}
    store = ApprovalStore(root)
    ap = store.decide(rec.get("approval_id"), bool(approve), decided_by=decided_by)
    # ★ [SA V0.16.19] 批准合并必须以审批台账真的落到 approved 为前提：
    #   原实现忽略 store.decide 结果，审批记录缺失/已被拒绝/已消费时
    #   decide(approve=True) 仍会 merge，等于绕过人工审批门。
    if approve and str((ap or {}).get("status") or "") != "approved":
        return {"ok": False, "error": "approval_not_approved",
                "iteration": rec, "approval": ap or {}}
    # ★ [SA V0.16.20] 反向同理：并发 approve 已成功后，reject 不得把已合并
    #   的迭代记录改成 rejected；审批缺失/已批准时拒绝返回 approval_not_rejected。
    if (not approve
            and str((ap or {}).get("status") or "") != "rejected"):
        return {"ok": False, "error": "approval_not_rejected",
                "iteration": rec, "approval": ap or {}}
    manager = WorktreeManager(root)
    if not approve:
        manager.discard(rec.get("worktree") or {})
        rec["status"] = "rejected"
        rec["decided_at"] = _now()
        rec["decided_by"] = str(decided_by)
        _save(root, rec)
        _push_feedback("小SA 的自我迭代被拒绝，worktree 已丢弃："
                       + str(rec.get("hypothesis") or "")[:200],
                       refs=[iteration_id, "rejected"])
        return {"ok": True, "iteration": rec, "approval": ap}
    merged = manager.merge(rec.get("worktree") or {}, "self-iteration merge: " + str(rec.get("hypothesis") or "")[:80])
    if not merged.get("ok"):
        manager.discard(rec.get("worktree") or {})
        rec["status"] = "merge_failed"
        rec["error"] = str(merged.get("output") or "")[:1500]
        rec["decided_at"] = _now()
        _save(root, rec)
        _push_feedback("小SA 自我迭代合并失败，已保留失败信息："
                       + str(rec.get("hypothesis") or "")[:200],
                       refs=[iteration_id, "merge_failed"])
        return {"ok": False, "error": "merge_failed", "iteration": rec, "merge": merged}
    head = manager.head()
    rec["status"] = "merged"
    rec["merge_head"] = head
    rec["decided_at"] = _now()
    rec["decided_by"] = str(decided_by)
    _save(root, rec)
    manager.discard(rec.get("worktree") or {})
    _push_feedback("小SA 的自我迭代已合并：" + str(rec.get("hypothesis") or "")[:200]
                   + "（merge " + str(head)[:12] + "）",
                   refs=[iteration_id, "merged"])
    try:
        from dgtf_engine.sa import self_kernel
        self_kernel.append_journal({"type": "self_iteration", "iteration_id": iteration_id,
                                    "status": "merged", "hypothesis": str(rec.get("hypothesis") or "")[:300],
                                    "merge_head": head})
    except Exception:
        pass
    return {"ok": True, "iteration": rec, "approval": ap, "merge": merged}


def rollback(root=None, iteration_id: str = "") -> dict:
    with _LOCK:
        return _rollback_locked(root=root, iteration_id=iteration_id)


def _rollback_locked(root=None, iteration_id: str = "") -> dict:
    root = Path(root or ROOT).resolve()
    rec = _load(root, iteration_id)
    if not rec or rec.get("status") != "merged":
        return {"ok": False, "error": "not_merged"}
    head = str(rec.get("merge_head") or "")
    if not head:
        return {"ok": False, "error": "merge_head_missing"}
    if not re.match(r"^[0-9a-fA-F]{7,40}$", head):
        return {"ok": False, "error": "merge_head_invalid"}
    r = _run(root, "git -c commit.gpgsign=false revert --no-edit -m 1 " + head, timeout=180)
    if not r.get("ok"):
        # ★ [SA V0.16.20] revert 冲突必须 abort，别把主仓库留在 REVERT_HEAD
        #   未合并态（否则后续自迭代被 main_dirty 永久挡住）。
        ab = _run(root, "git revert --abort", timeout=60)
        return {"ok": False, "error": "revert_failed", "output": r.get("output"),
                "aborted": bool(ab.get("ok")), "abort_output": ab.get("output")}
    rec["status"] = "rolled_back"
    rec["rolled_back_at"] = _now()
    _save(root, rec)
    return {"ok": True, "iteration": rec, "revert": r}


def list_iterations(root=None, limit: int = 30) -> dict:
    root = Path(root or ROOT).resolve()
    d = _ensure(root)
    rows = []
    for p in sorted(d.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:max(1, int(limit or 30))]:
        try:
            rows.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            pass
    return {"ok": True, "n": len(rows), "iterations": rows, "path": str(d)}


__all__ = ["propose", "decide", "rollback", "list_iterations"]
