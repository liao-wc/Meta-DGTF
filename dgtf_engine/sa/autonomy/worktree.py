# -*- coding: utf-8 -*-
"""Isolated git worktrees for autonomous self-modification (P2)."""
from __future__ import annotations

import shutil
import subprocess
import time
import uuid
from pathlib import Path


def _run(root, args, timeout=120):
    try:
        r = subprocess.run(["git"] + list(args), cwd=str(root),
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
        return {"ok": r.returncode == 0, "code": r.returncode,
                "output": ((r.stdout or "") + "\n" + (r.stderr or ""))[-4000:]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "code": -1,
                "output": "%s: %s" % (type(exc).__name__, exc)}


def _run_cancellable(root, args, timeout=120, cancel_path=None):
    """git 子进程：轮询 cancel 标记，命中立即 kill。"""
    try:
        pr = subprocess.Popen(["git"] + list(args), cwd=str(root),
                              stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True,
                              encoding="utf-8", errors="replace",
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "code": -1, "canceled": False,
                "output": "%s: %s" % (type(exc).__name__, exc)}
    started = time.time()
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
        if time.time() - started > timeout:
            try:
                pr.kill()
            except Exception:
                pass
            break
        time.sleep(0.2)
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


def _cleanup_stale_worktrees(root, ttl_s: float = 21600.0,
                             max_remove: int = 80) -> dict:
    """清理超过 TTL 的源码交付/池 worktree 临时目录，防止 git 元数据膨胀。"""
    import tempfile
    removed = 0
    temp = Path(tempfile.gettempdir())
    try:
        dirs = []
        for pat in ("sa_deliver_*", "sa_pool_*"):
            dirs.extend(temp.glob(pat))
        base = Path(root) / ".autonomy_worktrees"
        if base.is_dir():
            dirs.extend(base.glob("*"))
        now = time.time()
        for d in dirs[:max_remove]:
            try:
                if not d.is_dir():
                    continue
                if now - d.stat().st_mtime < ttl_s:
                    continue
            except Exception:
                continue
            try:
                _run(root, ["worktree", "unlock", str(d)], 20)
            except Exception:
                pass
            try:
                _run(root, ["worktree", "remove", "--force", str(d)], 30)
            except Exception:
                pass
            try:
                shutil.rmtree(d, ignore_errors=True)
                removed += 1
            except Exception:
                pass
        _run(root, ["worktree", "prune"], 60)
    except Exception:
        pass
    return {"removed": removed}


_LAST_CLEAN_TS = 0.0


class WorktreeManager:
    def __init__(self, root=".", base_dir: str = ""):
        self.root = Path(root).resolve()
        self.base = Path(base_dir) if base_dir else (
            self.root / ".autonomy_worktrees")
        self.base.mkdir(parents=True, exist_ok=True)

    def create(self, label: str = "", cancel_path=None,
               sparse: bool = False, paths=None) -> dict:
        global _LAST_CLEAN_TS
        try:
            if time.time() - _LAST_CLEAN_TS > 600:
                _LAST_CLEAN_TS = time.time()
                _cleanup_stale_worktrees(self.root)
        except Exception:
            pass
        wid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        branch = "autonomy/" + wid
        path = self.base / wid
        _add = ["worktree", "add"]
        if sparse:
            _add.append("--no-checkout")
        _add += ["-b", branch, str(path), "HEAD"]
        r = _run_cancellable(self.root, _add, 180, cancel_path)
        if r.get("canceled"):
            try:
                shutil.rmtree(path, ignore_errors=True)
            except Exception:
                pass
            _run(self.root, ["branch", "-D", branch], 30)
            return {"ok": False, "canceled": True, "error": "canceled"}
        if not r.get("ok"):
            return {"ok": False, "error": r.get("output") or "worktree_add_failed"}
        if sparse:
            sc = _run(path, ["sparse-checkout", "init", "--cone"], 60)
            _dirs = []
            for _p in (paths or []):
                _d = str(Path(str(_p)).parent).replace("\\", "/")
                if _d and _d != "." and _d not in _dirs:
                    _dirs.append(_d)
                # ★ [SA V0.16.20] 稀疏 worktree 必须带上测试与依赖目录，
                #   否则 test_cmd 找不到 dgtf_super_agent/tests/... 或同树模块，
                #   “测试通过才可合并”退化成只能跑不覆盖改动的窄测试。
                _top = str(_p).replace("\\", "/").split("/", 1)[0]
                if (_top in ("dgtf_engine", "dgtf_app", "dgtf_super_agent",
                             "scripts", "packages")
                        and _top not in _dirs
                        and (self.root / _top).exists()):
                    _dirs.append(_top)
            if not _dirs:
                _dirs = ["dgtf_super_agent", "scripts", "docs",
                         "dgtf_app", "dgtf_engine"]
            for _extra in ("dgtf_super_agent/tests", "scripts", "packages"):
                if _extra not in _dirs and (self.root / _extra).exists():
                    _dirs.append(_extra)
            ss = _run(path, ["sparse-checkout", "set"] + _dirs, 180)
            co = _run(path, ["checkout", "-f", "HEAD"], 300)
            if not (sc.get("ok") and ss.get("ok") and co.get("ok")):
                try:
                    shutil.rmtree(path, ignore_errors=True)
                except Exception:
                    pass
                _run(self.root, ["branch", "-D", branch], 30)
                return {"ok": False, "error": "sparse_checkout_failed",
                        "detail": [sc, ss, co]}
        return {"ok": True, "id": wid, "path": str(path),
                "branch": branch, "label": str(label or "")[:200],
                "sparse": sparse, "base_head": self.head()}

    def head(self) -> str:
        r = _run(self.root, ["rev-parse", "HEAD"], 20)
        return r.get("output", "").strip() if r.get("ok") else ""

    def status(self, worktree: dict) -> dict:
        path = (worktree or {}).get("path") or ""
        if not path or not Path(path).is_dir():
            return {"ok": False, "error": "worktree_missing"}
        r = _run(path, ["status", "--porcelain"], 20)
        return {"ok": True, "dirty": r.get("output", ""),
                "path": path}

    def commit(self, worktree: dict, message: str = "") -> dict:
        path = (worktree or {}).get("path") or ""
        if not path or not Path(path).is_dir():
            return {"ok": False, "error": "worktree_missing"}
        add = _run(path, ["add", "-A"], 60)
        if not add.get("ok"):
            return {"ok": False, "output": add.get("output", "")}
        env_note = ""
        # Worktree is isolated and already tested by the caller; hooks in a
        # sparse checkout can fail for missing files. Caller owns verification.
        r = _run(path, ["-c", "commit.gpgsign=false", "commit", "--no-verify",
                        "-m", message or "autonomy worktree change"], 120)
        if not r.get("ok") and "nothing to commit" not in str(r.get("output")):
            return {"ok": False, "output": r.get("output", "")}
        return {"ok": True, "output": r.get("output", "")}

    def discard(self, worktree: dict) -> dict:
        path = (worktree or {}).get("path") or ""
        branch = (worktree or {}).get("branch") or ""
        out = {}
        if path and Path(path).is_dir():
            out["remove"] = _run(self.root, ["worktree", "remove", "--force",
                                             path])
        if branch:
            out["branch"] = _run(self.root, ["branch", "-D", branch], 30)
        try:
            if path and Path(path).is_dir():
                shutil.rmtree(path, ignore_errors=True)
        except Exception:
            pass
        return {"ok": True, "discarded": True, "details": out}

    def list(self) -> dict:
        r = _run(self.root, ["worktree", "list", "--porcelain"], 20)
        return {"ok": bool(r.get("ok")), "output": r.get("output", "")}

    def merge(self, worktree: dict, message: str = "") -> dict:
        """Only call after tests/review; merges branch into current branch."""
        branch = (worktree or {}).get("branch") or ""
        if not branch:
            return {"ok": False, "error": "branch_required"}
        # Never merge over a dirty main tree: it would mix unrelated edits and
        # make rollback ambiguous. Self-iteration requires a clean index.
        st = _run(self.root, ["status", "--porcelain"], 30)
        _dirty = []
        for _line in str(st.get("output") or "").splitlines():
            _p = _line[3:].strip().strip('"')
            if _p.startswith((".autonomy_worktrees/", "dgtf_memory/", "tmp/")):
                continue
            if _p:
                _dirty.append(_line)
        if _dirty:
            return {"ok": False, "error": "main_dirty",
                    "output": chr(10).join(_dirty)[:2000]}
        r = _run(self.root, ["-c", "commit.gpgsign=false", "merge", "--no-ff",
                             branch, "-m",
                             message or ("autonomy merge " + branch)], 120)
        if not r.get("ok"):
            _run(self.root, ["merge", "--abort"], 60)
        return {"ok": bool(r.get("ok")), "output": r.get("output", "")}
