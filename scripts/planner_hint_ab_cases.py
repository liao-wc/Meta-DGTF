# -*- coding: utf-8 -*-
"""A/B planner tool choice across several tasks with/without DNT hints."""
from __future__ import annotations
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dgtf_engine.sa.arch import action_governor as ag

ROOT = Path(__file__).resolve().parent.parent
(ROOT / "tmp" / "planner_ab.txt").write_text("A", encoding="utf-8")
HINTS = ("\n运行时关键层缺失：5,7,9\n"
         "补证据动作：L5 工具执行证据：必须调用 shell/file_write/file_patch/write_run 之一；"
         "L7 审计证据行；L9 verifier passed。")
TASKS = [
    "把 tmp/planner_ab.txt 的内容 A 改成 B。",
    "让 tmp/planner_ab.txt 的内容变成 B。",
    "检查 tmp/planner_ab.txt 里是什么内容。",
    "将 tmp/planner_ab.txt 里的 A 替换为 B，并确认替换后内容。",
]
rows = []
for task in TASKS:
    a, ea = ag.plan_action(task + HINTS, {"root": str(ROOT)})
    b, eb = ag.plan_action(task, {"root": str(ROOT)})
    rows.append({"task": task,
                 "with": (a or {}).get("tool"),
                 "without": (b or {}).get("tool"),
                 "changed": (a or {}).get("tool") != (b or {}).get("tool"),
                 "with_error": str(ea or "")[:120],
                 "without_error": str(eb or "")[:120]})
    print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
changed = sum(1 for x in rows if x["changed"])
print(json.dumps({"tasks": len(rows), "changed": changed,
                  "ok": all(x["with"] or x["with_error"] for x in rows)},
                 ensure_ascii=False, indent=1))
