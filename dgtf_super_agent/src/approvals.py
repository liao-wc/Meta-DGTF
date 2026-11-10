# -*- coding: utf-8 -*-
"""人工审批队列：危险工具/动作的暂停与放行。"""
from __future__ import annotations

import json
import threading
import time


class ApprovalStore:
    def __init__(self):
        self.records = {}
        self.lock = threading.Lock()
        self._seq = 0

    @staticmethod
    def key(tool: str, args: dict) -> str:
        return str(tool) + "|" + json.dumps(args or {}, ensure_ascii=False,
                                            sort_keys=True)

    def request(self, tool: str, args: dict, reason: str = "") -> dict:
        with self.lock:
            self._seq += 1
            rid = "ap-" + str(int(time.time() * 1000)) + "-" + str(self._seq)
            rec = {"id": rid, "tool": str(tool), "args": dict(args or {}),
                   "reason": str(reason), "status": "pending",
                   "created_at": time.time(), "decided_at": None,
                   "note": ""}
            self.records[rid] = rec
            return dict(rec)

    def get(self, rid: str):
        with self.lock:
            rec = self.records.get(str(rid))
            return dict(rec) if rec else None

    def list(self, status: str = ""):
        with self.lock:
            vals = list(self.records.values())
            if status:
                vals = [x for x in vals if x.get("status") == status]
            return [dict(x) for x in vals]

    def is_approved(self, tool: str, args: dict) -> bool:
        key = self.key(tool, args)
        with self.lock:
            for rec in self.records.values():
                if (rec.get("status") == "approved"
                        and self.key(rec.get("tool"), rec.get("args")) == key):
                    return True
        return False

    def decide(self, rid: str, approve: bool, note: str = ""):
        with self.lock:
            rec = self.records.get(str(rid))
            if not rec:
                return None
            rec["status"] = "approved" if approve else "rejected"
            rec["decided_at"] = time.time()
            rec["note"] = str(note)
            return dict(rec)
