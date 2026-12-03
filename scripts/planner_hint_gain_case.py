# -*- coding: utf-8 -*-
"""Execute both planner choices and verify the hint changes the outcome."""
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
def plan(task):
    return ag.plan_action(task, {"root": str(ROOT)})
def reset():
    TARGET.write_text("A", encoding="utf-8")
reset()
a, ea = plan(TASK + HINTS)
print(json.dumps({"with": a, "err": ea}, ensure_ascii=False)[:800])
reset()
b, eb = plan(TASK)
print(json.dumps({"without": b, "err": eb}, ensure_ascii=False)[:800])
rows = []
for label, act in (("with", a), ("without", b)):
    reset()
    if not act or not act.get("tool"):
        rows.append({"label": label, "tool": None, "content": TARGET.read_text(encoding="utf-8")})
        continue
    ok, msg, ev, changed, risk = ag._exec(act["tool"], act.get("args") or {}, {"root": str(ROOT)})
    rows.append({"label": label, "tool": act.get("tool"), "ok": ok,
                 "content": TARGET.read_text(encoding="utf-8"),
                 "msg": str(msg)[:200]})
print(json.dumps({"rows": rows}, ensure_ascii=False, indent=1))
ok = ((a or {}).get("tool") in ("shell", "file_write", "file_patch")
      and (b or {}).get("tool") == "file_read"
      and rows[0]["content"].strip() == "B"
      and rows[1]["content"] == "A")
print(json.dumps({"ok": ok}, ensure_ascii=False))
raise SystemExit(0 if ok else 1)
