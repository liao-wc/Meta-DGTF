# -*- coding: utf-8 -*-
"""DGTF 引擎/验证器/记忆的 DSH 可调用命令行工具。

用法：
  python scripts/dgtf_tool.py list
  python scripts/dgtf_tool.py verify --task "任务" --answer "答案"
  python scripts/dgtf_tool.py verify --task-file task.txt --answer-file answer.txt
  python scripts/dgtf_tool.py engine --task "任务" --answer "答案"
  python scripts/dgtf_tool.py memory --action recall --query "关键词"
  python scripts/dgtf_tool.py memory --action remember --task "任务" --answer "答案"
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

TOOLS = [
    {"name": "dgtf_verify", "desc": "答案门控验证",
     "cmd": "python scripts/dgtf_tool.py verify --task <task> --answer <answer>"},
    {"name": "dgtf_engine", "desc": "完整 DGTF 引擎桥报告",
     "cmd": "python scripts/dgtf_tool.py engine --task <task> --answer <answer>"},
    {"name": "dgtf_memory_recall", "desc": "长期记忆召回",
     "cmd": "python scripts/dgtf_tool.py memory --action recall --query <q>"},
    {"name": "dgtf_memory_remember", "desc": "写入长期记忆",
     "cmd": "python scripts/dgtf_tool.py memory --action remember --task <task> --answer <answer>"},
]


def _read(value, file_path):
    if file_path:
        return Path(file_path).read_text(encoding="utf-8", errors="replace")
    return str(value or "")


def _emit(obj):
    print(json.dumps(obj, ensure_ascii=False))


def _engine(args):
    task = _read(args.task, args.task_file).strip()
    answer = _read(args.answer, args.answer_file).strip()
    if not task:
        _emit({"ok": False, "error": "task_required"})
        return 2
    try:
        from dgtf_engine.sa.arch import kernel as _kern
        _pack = _kern.pack(task, answer)
        _audit = _kern.audit_pack(_pack)
        gates = {"block": (not answer.strip()) or _audit.get("status") == "fail",
                 "status": _audit.get("status"),
                 "reports": _audit.get("reports") or {}}
        mods = {"kernel": {"pack": _pack.get("schema"),
                           "audit": _audit.get("status")}}
        report = {"ok": True, "modules": mods, "repairs": [],
                  "warnings": []}
        _emit({
            "ok": True,
            "tool": "dgtf_" + args.cmd,
            "task": task[:500],
            "answer_chars": len(answer),
            "module_keys": sorted(mods.keys())[:40],
            "answer_gates": gates,
            "blocked": bool(gates.get("block")),
            "report": report if args.cmd == "engine" else None,
        })
        return 0
    except Exception as exc:  # noqa: BLE001
        _emit({"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:300])})
        return 1


def _memory(args):
    try:
        from dgtf_super_agent.src.global_memory import GlobalMemory
        root = Path(args.root or ROOT)
        mem = GlobalMemory(root)
        if args.action == "recall":
            rows = mem.recall(args.query, limit=args.limit)
            _emit({"ok": True, "tool": "dgtf_memory_recall",
                   "query": args.query, "rows": rows})
            return 0
        if args.action == "remember":
            task = _read(args.task, "").strip()
            answer = _read(args.answer, "").strip()
            if not task or not answer:
                _emit({"ok": False, "error": "task_and_answer_required"})
                return 2
            changed = mem.remember(task, answer, channel="content",
                                   self_note="dgtf-tool",
                                   quality=args.quality, route="dsh-tool")
            _emit({"ok": True, "tool": "dgtf_memory_remember",
                   "remembered": bool(changed)})
            return 0
        _emit({"ok": False, "error": "unknown_action"})
        return 2
    except Exception as exc:  # noqa: BLE001
        _emit({"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:300])})
        return 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="DGTF tools for DSH")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    for name in ("verify", "engine"):
        p = sub.add_parser(name)
        p.add_argument("--task", default="")
        p.add_argument("--task-file", default="")
        p.add_argument("--answer", default="")
        p.add_argument("--answer-file", default="")
    p = sub.add_parser("memory")
    p.add_argument("--action", choices=("recall", "remember"), required=True)
    p.add_argument("--query", default="")
    p.add_argument("--task", default="")
    p.add_argument("--answer", default="")
    p.add_argument("--quality", type=float, default=60)
    p.add_argument("--limit", type=int, default=3)
    p.add_argument("--root", default="")
    args = ap.parse_args(argv)
    if args.cmd == "list":
        _emit({"ok": True, "tools": TOOLS})
        return 0
    if args.cmd in ("verify", "engine"):
        return _engine(args)
    if args.cmd == "memory":
        return _memory(args)
    _emit({"ok": False, "error": "unknown_command"})
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
