# -*- coding: utf-8 -*-
"""A/B the real planner with and without DNT retry hints."""
from __future__ import annotations
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dgtf_engine.sa.arch import action_governor as ag

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "tmp" / "planner_ab.txt"
TARGET.write_text("A", encoding="utf-8")
core = "修复 tmp/planner_ab.txt：把「A」替换为「B」。"
hints = ("\n运行时关键层缺失：5,7,9\n"
         "补证据动作：L5 工具执行证据：必须调用 shell/file_write/file_patch/write_run 之一；"
         "L7 审计证据行；L9 verifier passed。")
task_a = core + hints
task_b = core
res = {}
for key, task in (("with_hints", task_a), ("no_hints", task_b)):
    try:
        act, err = ag.plan_action(task, {"root": str(ROOT)})
    except Exception as exc:  # noqa: BLE001
        act, err = None, "%s: %s" % (type(exc).__name__, str(exc)[:300])
    res[key] = {"tool": (act or {}).get("tool"),
                "args": (act or {}).get("args"),
                "reason": str((act or {}).get("reason") or "")[:300],
                "error": str(err or "")[:300]}
    print(json.dumps({key: res[key]}, ensure_ascii=False), flush=True)
print(json.dumps({"ok": bool(res["with_hints"]["tool"] or res["no_hints"]["tool"]),
                  "changed": res["with_hints"]["tool"] != res["no_hints"]["tool"],
                  "with_tool": res["with_hints"]["tool"],
                  "without_tool": res["no_hints"]["tool"]},
                 ensure_ascii=False, indent=1))
