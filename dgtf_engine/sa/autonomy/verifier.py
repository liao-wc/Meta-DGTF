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



# ── 阶段一：动作/门禁映射 + 结构化错误回灌 ──────────────────────────
MAP_FILE = "docs/action_gate_map.json"
MAP_CACHE = {}


def load_gate_map(root="."):
    """读动作/门禁映射表；缺文件返回 fallback，不静默吞掉错误。"""
    p = Path(root) / MAP_FILE
    key = str(p)
    if key in MAP_CACHE:
        return MAP_CACHE[key]
    try:
        import json as _j
        data = _j.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or "rules" not in data:
            raise ValueError("bad schema")
    except Exception as exc:  # noqa: BLE001
        data = {"schema": "fallback", "rules": [], "gates": {},
                "fallback": ["fast_gate"], "_error": str(exc)[:200]}
    MAP_CACHE[key] = data
    return data


def infer_gates(changed, root="."):
    """从变更文件列表推断要跑的门禁。返回去重后的门禁名列表。

    按顺序匹配映射表规则；命中 docs/memory 类规则返回空列表；
    没有任何命中时回落到 fallback。
    """
    data = load_gate_map(root)
    # 注意：不能用 lstrip("./")——它会连开头的点一起剥掉，
    # 把 .workbuddy/memory/x.md 变成 workbuddy/memory/x.md 导致规则漏匹配。
    paths = []
    for x in (changed or []):
        p = str(x).replace("\\", "/")
        while p.startswith("./"):
            p = p[2:]
        paths.append(p)
    if not paths:
        return list(data.get("fallback") or [])
    gates, matched = [], False
    for rule in data.get("rules") or []:
        pat = str(rule.get("pattern") or "")
        hit = [p for p in paths if re.match(pat, p)]
        if not hit:
            continue
        matched = True
        for g in rule.get("gates") or []:
            if g not in gates:
                gates.append(g)
    if not matched:
        return list(data.get("fallback") or [])
    return gates


def structure_gate_failure(gate_name, test_result, changed=None, limit=1500):
    """把门禁失败输出压成结构化摘要，供模型回灌（本地模型对模糊描述容错低）。"""
    test = dict(test_result or {})
    out = str(test.get("output") or "")[-int(limit):]
    lines = [ln.rstrip() for ln in out.splitlines() if ln.strip()]
    hits = [ln for ln in lines if re.search(
        r"(?i)FAIL|error|exception|traceback|assert|不通过|错误|失败", ln)]
    # ★ 输出常是单行 JSON（如 check_ps_syntax），逐行匹配会把整行当一条诊断，
    #   等于没有诊断。这里解析出失败的条目与它们的 issues。
    json_hits = []
    blob = out.strip()
    if blob.startswith("{"):
        try:
            import json as _j
            d = _j.loads(blob)
            if isinstance(d, dict) and not d.get("ok", True):
                for item in (d.get("results") or []):
                    if isinstance(item, dict) and item.get("ok") is False:
                        json_hits.append("%s: %s" % (
                            item.get("path"), "；".join(
                                str(x) for x in (item.get("issues") or [])[:4])))
                if not json_hits and d.get("error"):
                    json_hits.append(str(d.get("error"))[:200])
        except Exception:
            pass
    return {
        "gate": str(gate_name),
        "exit_code": test.get("code", -1),
        "elapsed_s": test.get("elapsed_s"),
        "changed_files": list(changed or [])[:20],
        "diagnostics": (json_hits or hits or lines)[-12:],
        "hint": "先按 diagnostics 定位首个失败项修复，不要改判据语义；"
                "若为环境依赖（服务未起/端口占用）判 SKIP 而不是放宽断言。",
    }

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

    def _changed_files(self):
        """变更文件列表（用于推断门禁）。

        不用 `git status --porcelain` 解析：该格式行首的状态字符常为空格，
        而 _git() 会对整段输出 strip()，导致第一行的 X 位丢失、ln[3:] 吃掉
        路径首字符（实测 `dgtf_engine/...` 变成 `gtf_engine/...`）。
        `diff --name-only` 系列只输出路径，strip 安全。
        """
        files = []
        for args in (("diff", "--name-only"),
                     ("diff", "--cached", "--name-only"),
                     ("ls-files", "--others", "--exclude-standard")):
            out = self._git(*args)
            for ln in (out or "").splitlines():
                p = ln.strip().strip('"')
                if p:
                    files.append(p)
        return list(dict.fromkeys(files))

    def run_inferred_gates(self, changed=None) -> dict:
        """按动作/门禁映射表推断并依次跑门禁；首个失败即返回。"""
        changed = list(changed if changed is not None else self._changed_files())
        gates = infer_gates(changed, str(self.root))
        if not gates:
            return {"ok": True, "code": 0, "output": "no_gate_required",
                    "elapsed_s": 0, "gates": [], "changed": changed}
        total = 0.0
        for g in gates:
            r = self.run_gate(g, files=changed)
            total += float(r.get("elapsed_s") or 0)
            if not r.get("ok"):
                return {"ok": False, "code": r.get("code", -1),
                        "output": str(r.get("output") or "")[-2000:],
                        "elapsed_s": round(total, 1), "gates": gates,
                        "failed_gate": g, "changed": changed}
        return {"ok": True, "code": 0,
                "output": "gates_passed:" + ",".join(gates),
                "elapsed_s": round(total, 1), "gates": gates, "changed": changed}

    def run_tests(self, kind: str = "autonomy", timeout: int = 600) -> dict:
        kind = str(kind or "autonomy").lower()
        if kind == "auto":
            # 2026-12-09 接线：tests="auto" 时按变更文件推断门禁，而不是跳过验证。
            return self.run_inferred_gates()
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

    def run_gate(self, name: str, timeout: int = 0, files=None) -> dict:
        """按映射表里的命令跑单个门禁。

        files 非空且该门禁声明了 {files} 占位时，只扫描这些文件——
        否则改一个文件也要全量扫，慢且错误信息会被截断淹没。
        """
        data = load_gate_map(str(self.root))
        spec = (data.get("gates") or {}).get(name)
        if not spec:
            return {"ok": False, "code": -1,
                    "output": "unknown_gate:" + str(name), "elapsed_s": 0}
        cmd = list(spec.get("cmd") or [])
        if not cmd:
            return {"ok": False, "code": -1,
                    "output": "empty_gate_cmd:" + str(name), "elapsed_s": 0}
        if "{files}" in cmd:
            target = [str(f) for f in (files or []) if str(f)]
            if target:
                i = cmd.index("{files}")
                cmd = cmd[:i] + target + cmd[i + 1:]
            else:
                cmd = [c for c in cmd if c != "{files}"]
        return _run(cmd, self.root, timeout or int(spec.get("timeout_s") or 600))

    def verify_and_retry(self, changed, goal=None, max_rounds: int = 3,
                         fix_fn=None) -> dict:
        """门禁闭环：推断门禁 → 跑 → 失败结构化回灌 → 重试 → 换门禁兜底 → 标红。

        fix_fn(diagnostics: dict, round_no: int) -> bool
            返回 True 表示已做修复可以继续重试；False 表示无法继续。
        不传 fix_fn 时只跑一轮验证，不会假装在重试。
        """
        changed = list(changed or [])
        gates = infer_gates(changed, str(self.root))
        rounds = []
        if not gates:
            return {"ok": True, "reason": "no_gate_required", "gates": [],
                    "rounds": rounds, "changed": changed}
        for rd in range(1, max(1, int(max_rounds)) + 1):
            round_rec = {"round": rd, "results": {}}
            all_ok = True
            for g in gates:
                t = self.run_gate(g, files=changed)
                round_rec["results"][g] = t
                if not t.get("ok"):
                    all_ok = False
                    round_rec["diagnostic"] = structure_gate_failure(g, t, changed)
                    break
            rounds.append(round_rec)
            if all_ok:
                return {"ok": True, "reason": "gates_passed", "gates": gates,
                        "rounds": rounds, "changed": changed}
            diag = round_rec.get("diagnostic") or {}
            if fix_fn is None or rd >= max_rounds:
                return {"ok": False, "reason": "gates_failed", "gates": gates,
                        "diagnostic": diag, "rounds": rounds, "changed": changed}
            try:
                if not fix_fn(diag, rd):
                    return {"ok": False, "reason": "fix_refused", "gates": gates,
                            "diagnostic": diag, "rounds": rounds, "changed": changed}
            except Exception as exc:  # noqa: BLE001
                return {"ok": False, "reason": "fix_error",
                        "error": "%s: %s" % (type(exc).__name__, str(exc)[:300]),
                        "gates": gates, "diagnostic": diag,
                        "rounds": rounds, "changed": changed}
        return {"ok": False, "reason": "exhausted", "gates": gates,
                "rounds": rounds, "changed": changed}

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
