# -*- coding: utf-8 -*-
"""Verification gate: a goal is done only when evidence says so."""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
import uuid
from pathlib import Path


def _run(cmd, cwd, timeout=600):
    t0 = time.time()
    try:
        r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           timeout=max(5, int(timeout)))
        text = ((r.stdout or "") + "\n" + (r.stderr or ""))[-4000:]
        return {"ok": r.returncode == 0, "code": r.returncode,
                "output": text, "elapsed_s": round(time.time() - t0, 1)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "code": -1,
                "output": "%s: %s" % (type(exc).__name__, str(exc)[:300]),
                "elapsed_s": round(time.time() - t0, 1)}


class Verifier:
    def __init__(self, root=".", allow_rollback: bool = False,
                 allow_commit_rollback: bool = False):
        self.root = Path(root).resolve()
        self.allow_rollback = bool(allow_rollback)
        # 提交级回滚是独立开关：默认关。工作区回滚 ≠ 历史回滚，不能混为一谈。
        self.allow_commit_rollback = bool(allow_commit_rollback)
        self.dir = self.root / "dgtf_memory" / "autonomy" / "checkpoints"
        self.dir.mkdir(parents=True, exist_ok=True)

    def _git(self, *args) -> str:
        try:
            r = subprocess.run(["git"] + list(args), cwd=str(self.root),
                               capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=20)
            return (r.stdout or "").strip()
        except Exception:
            return ""

    def checkpoint(self, label: str = "") -> dict:
        cid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        head = self._git("rev-parse", "HEAD")
        dirty = self._git("status", "--porcelain")
        patch = self._git("diff", "--binary")
        path = self.dir / (cid + ".patch")
        try:
            path.write_text(patch, encoding="utf-8")
        except Exception:
            path = None
        rec = {"id": cid, "label": str(label or "")[:200],
               "head": head, "dirty_before": dirty,
               "patch": str(path) if path else "",
               "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
        (self.dir / (cid + ".json")).write_text(
            json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
        return rec

    def rollback(self, checkpoint: dict) -> dict:
        """Only rollback if the tree was clean at checkpoint time and no commit
        happened since. Never overwrites a dirty pre-existing workspace."""
        cp = dict(checkpoint or {})
        if not self.allow_rollback:
            return {"ok": False, "rolled_back": False,
                    "error": "rollback_disabled"}
        if cp.get("dirty_before"):
            return {"ok": False, "rolled_back": False,
                    "error": "workspace_was_dirty_at_checkpoint"}
        if self._git("rev-parse", "HEAD") != cp.get("head"):
            return {"ok": False, "rolled_back": False,
                    "error": "head_changed"}
        r = _run(["git", "checkout", "--", "."], self.root, 60)
        return {"ok": bool(r.get("ok")), "rolled_back": bool(r.get("ok")),
                "output": r.get("output", "")}

    def commits_since(self, checkpoint: dict) -> list:
        """指认 checkpoint 之后新增的提交集合（可审计，不猜）。"""
        head = str((checkpoint or {}).get("head") or "").strip()
        if not head:
            return []
        r = _run(["git", "log", "--format=%H", head + "..HEAD"],
                 self.root, 30)
        if not r.get("ok"):
            return []
        return [x.strip() for x in str(r.get("output") or "").splitlines()
                if x.strip()]

    def rollback_commits(self, checkpoint: dict) -> dict:
        """撤销 checkpoint 之后**已提交**的内容（含 merge）。

        ★ 不用 reset --hard / checkout -- . 改历史：用 revert 逐个反向撤销，
        保留可追溯record。仅在 allow_commit_rollback=True 且 commit 集合非空
        时动作；任何一步失败立即停并回报，不假装回滚成功。
        """
        if not self.allow_commit_rollback:
            return {"ok": False, "rolled_back": False,
                    "error": "commit_rollback_disabled"}
        commits = self.commits_since(checkpoint)
        if not commits:
            return {"ok": True, "rolled_back": False, "reason": "no_new_commits",
                    "commits": []}
        reverted = []
        for sha in commits:
            r = _run(["git", "revert", "--no-edit", sha], self.root, 120)
            if not r.get("ok"):
                return {"ok": False, "rolled_back": False,
                        "error": "revert_failed", "sha": sha,
                        "commits": commits, "reverted": reverted,
                        "output": r.get("output", "")[-1500:]}
            reverted.append(sha)
        post = self._git("rev-parse", "HEAD")
        return {"ok": True, "rolled_back": True, "commits": commits,
                "reverted": reverted, "head_before": (checkpoint or {}).get("head"),
                "head_after": post,
                "method": "git_revert_no_history_rewrite"}

    def run_tests(self, kind: str = "autonomy", timeout: int = 600) -> dict:
        kind = str(kind or "autonomy").lower()
        if kind in ("autonomy", "unit", "su"):
            cmd = ["python", "-m", "unittest", "discover",
                   "-s", "dgtf_super_agent/tests", "-t", "dgtf_super_agent"]
        elif kind in ("fast", "fast_gate"):
            cmd = ["python", "fast_gate.py"]
        elif kind in ("acceptance", "final"):
            cmd = ["python", "scripts/final_acceptance.py", "--skip-service"]
        else:
            return {"ok": False, "error": "unknown_test_kind:" + kind}
        return _run(cmd, self.root, timeout)

    def _check_outputs(self, goal: dict) -> dict:
        text = (str(goal.get("title") or "") + " "
                + str(goal.get("objective") or ""))
        paths = re.findall(
            r"((?:docs|dgtf_super_agent|dgtf_app|scripts|capabilities)"
            r"/[A-Za-z0-9_./-]+\.(?:md|json|txt|py|yaml|yml|html|css|js))",
            text)
        bad = ("未写入", "无法写入", "不能写入", "无法判定", "无法确认",
               "不能声称", "未发现名为", "为假", "未生成", "未满足",
               "不可判定", "未证实", "不宣称", "尚未完成", "不能完成")
        checked = []
        for rel in dict.fromkeys(paths):
            path = self.root / rel
            if not path.is_file():
                return {"ok": False, "reason": "output_missing",
                        "error": "expected output missing: " + rel,
                        "files": checked}
            try:
                body = path.read_text(encoding="utf-8", errors="replace")
            except Exception:
                body = ""
            if not body.strip():
                return {"ok": False, "reason": "output_empty",
                        "error": "expected output empty: " + rel,
                        "files": checked}
            if any(w in body for w in bad) and "已写入" not in body:
                return {"ok": False, "reason": "output_refusal",
                        "error": "output looks like refusal: " + rel,
                        "files": checked}
            checked.append({"path": rel, "bytes": len(body),
                            "excerpt": body[:600]})
        return {"ok": True, "files": checked}

    def verify(self, goal: dict, result: dict, checkpoint: dict = None,
               tests: str = "") -> dict:
        result = dict(result or {})
        evidence = []
        ok = bool(result.get("ok"))
        if not ok:
            return {"ok": False, "reason": "action_failed",
                    "error": str(result.get("error") or result.get("stop_reason")
                                 or "result_not_ok")[:1000],
                    "evidence": evidence, "tests": {}}
        outputs = self._check_outputs(goal)
        if not outputs.get("ok"):
            return {"ok": False, "reason": outputs.get("reason"),
                    "error": outputs.get("error"),
                    "evidence": evidence, "tests": {}, "outputs": outputs}
        for f in outputs.get("files") or []:
            evidence.append("output:%s bytes=%s" % (f.get("path"), f.get("bytes")))
            if f.get("excerpt"):
                evidence.append("output_excerpt:" + str(f.get("excerpt")))
        if str(result.get("answer") or "").strip():
            evidence.append("answer:" + str(result.get("answer"))[:300])
        test = {}
        if tests:
            test = self.run_tests(tests)
            evidence.append("tests:%s ok=%s" % (tests, test.get("ok")))
            if not test.get("ok"):
                return {"ok": False, "reason": "tests_failed",
                        "error": str(test.get("output") or "")[-1500:],
                        "evidence": evidence, "tests": test}
        try:
            diff = self._git("diff", "--stat")
            if diff:
                evidence.append("git_diff:" + diff[-1000:])
        except Exception:
            pass
        return {"ok": True, "reason": "verified", "evidence": evidence,
                "tests": test, "checkpoint": checkpoint or {}}

    def summary(self) -> dict:
        try:
            n = len(list(self.dir.glob("*.json")))
        except Exception:
            n = 0
        return {"dir": str(self.dir), "checkpoints": n,
                "allow_rollback": self.allow_rollback,
                "allow_commit_rollback": self.allow_commit_rollback}
