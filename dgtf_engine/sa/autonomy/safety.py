# -*- coding: utf-8 -*-
"""执行前安全门禁：不可逆操作先审批，失败可回滚到 checkpoint。

设计红线（对齐项目约定）：
- 审批发生在**执行之前**，不是事后补录；pending 时主循环必须停在该目标，
  不偷偷换下一个目标、不伪造完成。
- 审批状态落 `dgtf_memory/autonomy/approvals.json`，脱离 App 也能工作
  （不依赖 dgtf_app 的 SQLite）——进程级 worker 同样受门禁约束。
- 判定 verdict 可拆因：allow / require_approval / pending / rejected /
  approved / consumed，0 变化也能说清原因。
- 分类按"入口数"保护：命令、目标标题/说明、action task 三处都扫。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path

from dgtf_engine.sa.file_lock import exclusive

# 不可逆 / 高危操作特征。命中即 require_approval（不是拒绝，是等人拍板）。
IRREVERSIBLE_PATTERNS = [
    r"\brm\s+-rf\b", r"\bdel\s+/[sSfFqQ]", r"\bshutil\.rmtree\b",
    r"\breset\s+--hard\b", r"\bgit\s+clean\s+-fd", r"\bgit\s+push\s+--force\b",
    r"\bforce\s+push\b", r"\bDROP\s+TABLE\b", r"\bDELETE\s+FROM\b",
    r"\bkubectl\s+delete\b", r"\bterraform\s+destroy\b",
    r"不可逆", r"强制推送", r"删除全部分支", r"清空(目录|数据库|表)",
    r"\bformat\s+[cC]:", r"\bshutdown\b", r"\btaskkill\b",
]

_APPROVAL_VERDICTS = ("allow", "require_approval", "pending",
                      "rejected", "approved", "consumed")


def _text_of(goal: dict, action: dict) -> str:
    parts = [str((goal or {}).get("title") or ""),
             str((goal or {}).get("objective") or ""),
             str((action or {}).get("task") or ""),
             str((action or {}).get("command") or "")]
    return "\n".join(parts)


def classify(goal: dict, action: dict) -> dict:
    """返回 {irreversible, matches, risk}。纯函数，判据可直接测。"""
    text = _text_of(goal, action)
    matches = []
    for pat in IRREVERSIBLE_PATTERNS:
        if re.search(pat, text, re.IGNORECASE):
            matches.append(pat)
    risk = "critical" if matches else (
        "high" if any(w in text for w in ("部署", "生产", "写入", "修改", "运行"))
        else "low")
    return {"irreversible": bool(matches), "matches": matches, "risk": risk}


def _atomic_write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp-" + os.urandom(4).hex())
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    for _ in range(8):
        try:
            os.replace(str(tmp), str(path))
            return
        except PermissionError:
            time.sleep(0.05)
    tmp.unlink(missing_ok=True)
    raise PermissionError("atomic write failed: " + str(path))


class ApprovalStore:
    """文件持久审批门。key=goal_id；同一目标 attempt 内幂等。"""

    def __init__(self, root=".", path: str = ""):
        self.root = Path(root).resolve()
        self.path = Path(path) if path else (
            self.root / "dgtf_memory" / "autonomy" / "approvals.json")
        self._lock = threading.RLock()
        if not self.path.is_file():
            _atomic_write(self.path, {"schema": "meta_dgtf.autonomy.approvals.v1",
                                      "items": []})

    def _load(self) -> dict:
        try:
            obj = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            obj = {}
        obj.setdefault("items", [])
        return obj

    def _find(self, obj, approval_id=""):
        for x in obj.get("items", []):
            if str(x.get("approval_id")) == str(approval_id):
                return x
        return None

    def request(self, goal: dict, action: dict, classification: dict = None) -> dict:
        gid = str((goal or {}).get("id") or "")
        cls = classification or classify(goal, action)
        sig = hashlib.sha1((gid + "|" + str(cls.get("matches") or [])).encode(
            "utf-8")).hexdigest()[:12]
        with self._lock:
            with exclusive(self.path):
                obj = self._load()
                # 幂等：同 goal + 同 sig 的 pending/approved 不重复建。
                for x in obj.get("items", []):
                    if (str(x.get("goal_id")) == gid
                            and str(x.get("sig")) == sig
                            and x.get("status") in ("pending", "approved")):
                        return dict(x)
                rec = {"approval_id": "ap-" + os.urandom(6).hex(),
                       "goal_id": gid,
                       "goal_title": str((goal or {}).get("title") or "")[:200],
                       "sig": sig, "status": "pending",
                       "risk": str(cls.get("risk") or "high"),
                       "matches": list(cls.get("matches") or []),
                       "reason": "irreversible operation requires human approval",
                       "command": str((action or {}).get("command") or "")[:1000],
                       "created": time.time(), "decided_at": 0, "decided_by": ""}
                obj["items"].append(rec)
                _atomic_write(self.path, obj)
                return dict(rec)

    def get(self, approval_id: str) -> dict:
        with self._lock:
            x = self._find(self._load(), approval_id)
            return dict(x) if x else {}

    def get_for_goal(self, goal_id: str) -> dict:
        with self._lock:
            for x in self._load().get("items", []):
                if str(x.get("goal_id")) == str(goal_id):
                    return dict(x)
        return {}

    def decide(self, approval_id: str, approve: bool, decided_by: str = "") -> dict:
        with self._lock:
            with exclusive(self.path):
                obj = self._load()
                x = self._find(obj, approval_id)
                if not x:
                    return {}
                if x.get("status") != "pending":
                    return dict(x)
                x["status"] = "approved" if approve else "rejected"
                x["decided_at"] = time.time()
                x["decided_by"] = str(decided_by or "human")[:120]
                _atomic_write(self.path, obj)
                return dict(x)

    def consume(self, approval_id: str) -> dict:
        with self._lock:
            with exclusive(self.path):
                obj = self._load()
                x = self._find(obj, approval_id)
                if not x or x.get("status") != "approved":
                    return dict(x or {})
                x["status"] = "consumed"
                x["consumed_at"] = time.time()
                _atomic_write(self.path, obj)
                return dict(x)

    def pending(self) -> list:
        with self._lock:
            return [dict(x) for x in self._load().get("items", [])
                    if x.get("status") == "pending"]


class SafetyGate:
    """执行前门禁：check 后要么 allow，要么 blocked（含 approval 记录）。"""

    def __init__(self, root=".", approval_store: ApprovalStore = None,
                 enabled: bool = True):
        self.root = Path(root).resolve()
        self.store = approval_store or ApprovalStore(self.root)
        self.enabled = bool(enabled)

    def check(self, goal: dict, action: dict) -> dict:
        cls = classify(goal, action)
        if not self.enabled or not cls.get("irreversible"):
            return {"verdict": "allow", "irreversible": False,
                    "risk": cls.get("risk"), "matches": []}
        gid = str((goal or {}).get("id") or "")
        prior = self.store.get_for_goal(gid)
        if prior and prior.get("status") == "pending":
            return {"verdict": "pending", "irreversible": True,
                    "risk": cls.get("risk"), "matches": cls.get("matches"),
                    "approval": prior}
        if prior and prior.get("status") == "rejected":
            return {"verdict": "rejected", "irreversible": True,
                    "risk": cls.get("risk"), "matches": cls.get("matches"),
                    "approval": prior}
        if prior and prior.get("status") == "approved":
            return {"verdict": "approved", "irreversible": True,
                    "risk": cls.get("risk"), "matches": cls.get("matches"),
                    "approval": prior}
        rec = self.store.request(goal, action, cls)
        return {"verdict": "require_approval", "irreversible": True,
                "risk": cls.get("risk"), "matches": cls.get("matches"),
                "approval": rec}

    def summary(self) -> dict:
        return {"enabled": self.enabled, "pending": len(self.store.pending()),
                "path": str(self.store.path)}
