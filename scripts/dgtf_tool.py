# -*- coding: utf-8 -*-
"""DGTF 引擎/验证器的 DSH 可调用命令行工具。

用法：
  python scripts/dgtf_tool.py verify --task "任务" --answer "答案"
  python scripts/dgtf_tool.py verify --task-file task.txt --answer-file answer.txt
  python scripts/dgtf_tool.py engine --task "任务" --answer "答案"
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _read(value, file_path):
    if file_path:
        return Path(file_path).read_text(encoding="utf-8", errors="replace")
    return str(value or "")


def main(argv=None):
    ap = argparse.ArgumentParser(description="DGTF engine/verifier tool for DSH")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("verify", "engine"):
        p = sub.add_parser(name)
        p.add_argument("--task", default="")
        p.add_argument("--task-file", default="")
        p.add_argument("--answer", default="")
        p.add_argument("--answer-file", default="")
    args = ap.parse_args(argv)
    task = _read(args.task, args.task_file).strip()
    answer = _read(args.answer, args.answer_file).strip()
    if not task:
        print(json.dumps({"ok": False, "error": "task_required"}, ensure_ascii=False))
        return 2
    try:
        from dgtf_super_agent.src.dgtf_engine_bridge import run_engine_bridge
        report = run_engine_bridge(
            task,
            {"answer": {"lane": "answer", "status": "done", "output": answer}},
            {}, answer, quality={"score": 80})
        mods = report.get("modules") or {}
        gates = mods.get("answer_gates") or {}
        out = {
            "ok": True,
            "tool": "dgtf_" + args.cmd,
            "task": task[:500],
            "answer_chars": len(answer),
            "module_keys": sorted(mods.keys())[:40],
            "answer_gates": gates,
            "blocked": bool(gates.get("block")),
            "report": report if args.cmd == "engine" else None,
        }
        print(json.dumps(out, ensure_ascii=False))
        return 0
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:300])}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
