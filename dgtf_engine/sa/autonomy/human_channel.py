# -*- coding: utf-8 -*-
"""人类协作通道：SA 主动问人 → 挂起 → 收答复 → 恢复。

设计红线：
- 问与答都落盘（dgtf_memory/autonomy/human_channel.json），跨进程可见：
  App 内线程、独立 worker、CLI 答复三者看到同一份状态。
- 挂起是真实的：loop 在 pending question 上不调用 runner、不把目标算 done。
- verdict 可拆因：pending / answered / rejected / expired / no_question。
- 本模块只负责"问与答"的持久状态；把问题送到邮件/IM 是外部适配层（④）
  的职责，通过 emit 事件解耦，不在本模块里硬编码任何外部服务。
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

ASK_PATTERNS = ("询问人", "请求人工", "需要人工决定", "请示", "asks human",
                "human decision", "请确认后", "等待确认")


def needs_human(goal: dict, action: dict = None) -> bool:
    text = " ".join([str((goal or {}).get("title") or ""),
                     str((goal or {}).get("objective") or "")])
    if (goal or {}).get("needs_human"):
        return True
    return any(p.lower() in text.lower() for p in ASK_PATTERNS)


class HumanChannel:
    def __init__(self, root=".", path: str = ""):
        self.root = Path(root).resolve()
        self.path = Path(path) if path else (
            self.root / "dgtf_memory" / "autonomy" / "human_channel.json")
        self._lock = threading.RLock()
        if not self.path.is_file():
            self._write({"schema": "meta_dgtf.autonomy.human.v1", "items": []})

    def _load(self) -> dict:
        try:
            obj = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            obj = {}
        obj.setdefault("items", [])
        return obj

    def _write(self, obj: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp-" + os.urandom(4).hex())
        tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        for _ in range(8):
            try:
                os.replace(str(tmp), str(self.path))
                return
            except PermissionError:
                time.sleep(0.05)
        tmp.unlink(missing_ok=True)
        raise PermissionError("write failed: " + str(self.path))

    def ask(self, question: str, context: str = "", goal_id: str = "",
            ttl_s: float = 86400.0) -> dict:
        """发起一个问题；同一 goal_id + question 幂等。"""
        q = str(question or "").strip()
        if not q:
            return {}
        with self._lock:
            obj = self._load()
            for x in obj["items"]:
                if (str(x.get("goal_id")) == str(goal_id)
                        and str(x.get("question")) == q
                        and x.get("status") == "pending"):
                    return dict(x)
            rec = {"qid": "q-" + os.urandom(6).hex(),
                   "goal_id": str(goal_id or ""),
                   "question": q[:1000], "context": str(context or "")[:2000],
                   "status": "pending", "answer": "", "created": time.time(),
                   "answered_at": 0, "answered_by": "",
                   "expires_at": time.time() + max(60.0, float(ttl_s))}
            obj["items"].append(rec)
            self._write(obj)
            return dict(rec)

    def answer(self, qid: str, answer: str, answered_by: str = "human") -> dict:
        with self._lock:
            obj = self._load()
            for x in obj["items"]:
                if str(x.get("qid")) == str(qid) and x.get("status") == "pending":
                    x["status"] = "answered"
                    x["answer"] = str(answer or "")[:4000]
                    x["answered_at"] = time.time()
                    x["answered_by"] = str(answered_by or "human")[:120]
                    self._write(obj)
                    return dict(x)
        return {}

    def reject(self, qid: str, answered_by: str = "human") -> dict:
        with self._lock:
            obj = self._load()
            for x in obj["items"]:
                if str(x.get("qid")) == str(qid) and x.get("status") == "pending":
                    x["status"] = "rejected"
                    x["answered_at"] = time.time()
                    x["answered_by"] = str(answered_by or "human")[:120]
                    self._write(obj)
                    return dict(x)
        return {}

    def status(self, qid: str = "", now: float = None) -> dict:
        now = float(now if now is not None else time.time())
        with self._lock:
            for x in self._load()["items"]:
                if qid and str(x.get("qid")) != str(qid):
                    continue
                if x.get("status") == "pending" and now > float(
                        x.get("expires_at") or 0):
                    return {"verdict": "expired", "qid": x.get("qid"),
                            "item": dict(x)}
                return {"verdict": str(x.get("status") or "unknown"),
                        "qid": x.get("qid"), "item": dict(x)}
        return {"verdict": "no_question", "qid": str(qid or "")}

    def pending(self) -> list:
        with self._lock:
            return [dict(x) for x in self._load()["items"]
                    if x.get("status") == "pending"]

    def answered_for_goal(self, goal_id: str) -> dict:
        with self._lock:
            rows = [x for x in self._load()["items"]
                    if str(x.get("goal_id")) == str(goal_id)
                    and x.get("status") == "answered"]
            return dict(rows[-1]) if rows else {}
