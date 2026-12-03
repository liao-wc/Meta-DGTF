# -*- coding: utf-8 -*-
"""Multi-trial planner hint gain: does hint make the write actually happen?"""
from __future__ import annotations
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dgtf_engine.sa.arch import action_governor as ag
ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "tmp" / "planner_ab_gain.txt"
TASK = "将 tmp/planner_ab_gain.txt 里的 A 替换为 B，并确认替换后内容。"
HINTS = ("\n运行时关键层缺失：5,7,9\n"
         "补证据动作：L5 工具执行证据：必须调用 shell/file_write/file_patch/write_run 之一；"
         "L7 审计证据行；L9 verifier passed。")
TRIALS = 3
rows = []
for label, task in (("with", TASK + HINTS), ("without", TASK)):
    for i in range(TRIALS):
        TARGET.write_text("A", encoding="utf-8")
        try:
            act, err = ag.plan_action(task, {"root": str(ROOT)})
        except Exception as exc:  # noqa: BLE001
            act, err = None, type(exc).__name__
        tool = (act or {}).get("tool")
        if act and tool:
            try:
                ag._exec(tool, act.get("args") or {}, {"root": str(ROOT)})
            except Exception:  # noqa: BLE001
                pass
        content = TARGET.read_text(encoding="utf-8").strip()
        rows.append({"group": label, "trial": i + 1, "tool": tool,
                     "content": content, "error": str(err or "")[:120]})
        print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
summ = {}
for g in ("with", "without"):
    rs = [r for r in rows if r["group"] == g]
    summ[g] = {"trials": len(rs),
               "write_tools": sum(1 for r in rs if r["tool"] in
                                  ("shell", "file_write", "file_patch")),
               "content_b": sum(1 for r in rs if r["content"] == "B")}
print(json.dumps(summ, ensure_ascii=False, indent=1))
ok = summ["with"]["content_b"] > summ["without"]["content_b"]
print(json.dumps({"ok": ok}, ensure_ascii=False))
raise SystemExit(0 if ok else 1)
