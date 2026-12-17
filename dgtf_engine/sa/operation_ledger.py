# -*- coding: utf-8 -*-
"""SA 副作用幂等账本（durable execution 的 operation_id 模式）。

前沿实践（2026）：长任务恢复后重复发邮件/重复写文件不是模型 bug，而是执行层问题；
用确定性 operation_id 在**执行前**落账，已完成的直接回放记录结果，未完成/崩溃中的
重新执行（at-least-once + 幂等键），把「恰好一次」的语义交给工具本身。

纪律：
- 只包裹写类工具（未登记的未知工具按写类处理，保守）；只读工具原样执行；
- 不存 task/final 原文，只存 scope hash、工具名、op_id、状态与裁剪后的 tool result；
- 任何失败静默/透传，不反过来打断主链路。
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path

LEDGER_REL = "dgtf_memory/sa_operations/ledger.jsonl"
MAX_LINES = 5000
RESULT_CHARS = 8000

# 明确只读/无副作用的工具；未知工具一律按有副作用处理。
READ_ONLY_TOOLS = frozenset({
    "read_file", "list_files", "find_files", "search_text", "ocr_image",
    "transcribe_audio", "read_docx", "read_xlsx", "read_pptx", "read_pdf",
    "read_csv", "read_json", "read_skill", "list_skills", "read_memory",
    "search_memory", "list_skills", "update_plan", "ask_user",
})

_LOCK = threading.Lock()
_CACHE = {"path": "", "index": {}, "lines": 0}


def is_mutating(tool: str) -> bool:
    return str(tool or "") not in READ_ONLY_TOOLS


def scope_hash(task: str, role: str = "") -> str:
    return hashlib.sha256(
        ("op-scope|%s|%s" % (str(task or ""), str(role or ""))).encode(
            "utf-8", "replace")).hexdigest()[:24]


def canonical_args(args) -> str:
    try:
        return json.dumps(args or {}, sort_keys=True, ensure_ascii=False,
                          separators=(",", ":"), default=str)[:4000]
    except Exception:  # noqa: BLE001
        return str(args or "")[:4000]


def operation_id(scope: str, tool: str, args, call_id: str = "") -> str:
    raw = "op|%s|%s|%s|%s" % (scope, tool, canonical_args(args), call_id)
    return hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()[:32]


def _path(root) -> Path:
    return Path(root or ".").resolve() / LEDGER_REL


def _json_safe(x, limit=RESULT_CHARS):
    try:
        s = json.dumps(x, ensure_ascii=False, default=str)
    except Exception:  # noqa: BLE001
        s = str(x)
    return s[:limit]


class Ledger:
    """文件支持的轻量幂等账本；同一进程内线程安全。"""

    def __init__(self, root="."):
        self.root = str(Path(root or ".").resolve())

    def _load(self, path: Path) -> dict:
        raw = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
        lines = [ln for ln in raw.splitlines() if ln.strip()]
        index = {}
        for ln in lines[-MAX_LINES:]:
            try:
                d = json.loads(ln)
            except Exception:  # noqa: BLE001
                continue
            oid = str(d.get("operation_id") or "")
            if oid:
                index[oid] = d
        return index, lines

    def _append(self, rec: dict) -> None:
        path = _path(self.root)
        path.parent.mkdir(parents=True, exist_ok=True)
        with _LOCK:
            if _CACHE["path"] != str(path):
                index, lines = self._load(path)
                _CACHE.update({"path": str(path), "index": index, "lines": len(lines)})
            lines = None
            if path.is_file():
                lines = [ln for ln in path.read_text(
                    encoding="utf-8", errors="replace").splitlines() if ln.strip()]
            if lines is None:
                lines = []
            lines.append(json.dumps(rec, ensure_ascii=False))
            if len(lines) > MAX_LINES:
                lines = lines[-MAX_LINES:]
                tmp = path.with_suffix(".tmp")
                tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
                import os as _os
                _os.replace(str(tmp), str(path))
            else:
                with path.open("a", encoding="utf-8") as f:
                    f.write(lines[-1] + "\n")
            _CACHE["index"][str(rec.get("operation_id") or "")] = rec
            _CACHE["lines"] = len(lines)

    def begin(self, operation_id: str, scope: str, tool: str, args) -> dict:
        """返回 {replay, status, result}；done → replay，否则登记 inflight。"""
        oid = str(operation_id or "")
        if not oid:
            return {"replay": False, "status": "no_op_id"}
        try:
            path = _path(self.root)
            if _CACHE["path"] != str(path):
                index, lines = self._load(path)
                _CACHE.update({"path": str(path), "index": index, "lines": len(lines)})
            prev = _CACHE["index"].get(oid) or {}
            if prev.get("status") == "done":
                return {"replay": True, "status": "done",
                        "result": self._parse_result(prev.get("result"))}
            self._append({"ts": time.time(), "operation_id": oid,
                          "scope": scope, "tool": str(tool or "")[:80],
                          "status": "inflight"})
            return {"replay": False, "status": "inflight"}
        except Exception as exc:  # noqa: BLE001
            return {"replay": False, "status": "ledger_error",
                    "error": str(exc)[:120]}

    @staticmethod
    def _parse_result(s):
        if not s:
            return None
        try:
            return json.loads(s)
        except Exception:  # noqa: BLE001
            return {"ok": True, "replayed": True, "raw": str(s)[:500]}

    def complete(self, operation_id: str, result) -> None:
        try:
            self._append({"ts": time.time(), "operation_id": operation_id,
                          "status": "done", "result": _json_safe(result)})
        except Exception:  # noqa: BLE001
            pass

    def fail(self, operation_id: str, error: str) -> None:
        try:
            self._append({"ts": time.time(), "operation_id": operation_id,
                          "status": "failed", "error": str(error)[:600]})
        except Exception:  # noqa: BLE001
            pass

    def guard(self, scope: str, tool: str, args, call_id: str, executor):
        """有副作用才包裹；返回 (result, meta)。"""
        if not is_mutating(tool):
            return executor(), {"guarded": False}
        oid = operation_id(scope, tool, args, call_id)
        d = self.begin(oid, scope, tool, args)
        if d.get("replay"):
            return (d.get("result") if isinstance(d.get("result"), dict)
                    else {"ok": True, "replayed": True}), {
                        "guarded": True, "replayed": True, "operation_id": oid}
        try:
            result = executor()
        except Exception as exc:  # noqa: BLE001
            self.fail(oid, "%s: %s" % (type(exc).__name__, exc))
            raise
        self.complete(oid, result)
        return result, {"guarded": True, "replayed": False, "operation_id": oid}
