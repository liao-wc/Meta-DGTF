# -*- coding: utf-8 -*-
"""真实验收：自然语言任务 → DeepSeek 网页版规划 → 动作白名单校验 → 执行。"""
from __future__ import annotations

import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src.planned_actions_backend import PlannedActionsBackend  # noqa: E402


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="plan_web_"))
    task = "在 tmp 目录下新建文件 plan_e2e.txt，文件内容写 PLAN_WEB_OK。只输出动作 JSON。"
    events = []
    t0 = time.time()
    b = PlannedActionsBackend(wait_s=40)
    r = b.run(task, {"root": str(tmp)}, emit=events.append)
    print("elapsed=%.1fs ok=%s note=%r" % (time.time() - t0, r.ok, r.note[:200]))
    print("answer=%r" % (r.answer or "")[:400])
    for e in events:
        if e.get("type") in ("plan", "plan_reject", "plan_action"):
            print("event:", {k: str(v)[:160] for k, v in e.items()})
    f = tmp / "tmp" / "plan_e2e.txt"
    print("file exists=%s content=%r" % (
        f.is_file(), f.read_text(encoding="utf-8") if f.is_file() else ""))
    hit = f.is_file() and f.read_text(encoding="utf-8").strip() == "PLAN_WEB_OK"
    print("evidence dir:", tmp)
    print("[结果]", "PASS" if r.ok and hit else "FAIL")
    return 0 if r.ok and hit else 1


if __name__ == "__main__":
    sys.exit(main())
