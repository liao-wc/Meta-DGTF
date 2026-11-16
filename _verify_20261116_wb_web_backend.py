# -*- coding: utf-8 -*-
"""真实验收：workbuddy_web 后端走 browser-mcp 复用已登录网页版会话。"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src import backend_dispatch as bd  # noqa: E402
from dgtf_super_agent.src.backend_impls import build_registry  # noqa: E402


def main() -> int:
    reg = build_registry()
    b = reg.get("workbuddy_web")
    print("available:", b.available({}))
    events = []
    t0 = time.time()
    out = bd.dispatch("请只回复 WB_BACKEND_OK 十四个字符，不要其他内容。",
                      {"backend": "workbuddy_web", "web_wait_s": 45},
                      reg, emit=events.append)
    print("elapsed=%.1fs ok=%s backend=%s stop=%s" % (
        time.time() - t0, out["ok"], out["backend"], out["stop_reason"]))
    print("answer=%r" % str(out.get("answer") or "")[:300])
    for a in out["attempts"]:
        print("attempt:", a)
    for e in events:
        if e.get("type") == "workbuddy_web":
            print("event:", e)
    hit = "WB_BACKEND_OK" in str(out.get("answer") or "")
    print("[结果]", "PASS" if out["ok"] and hit else "FAIL")
    return 0 if out["ok"] and hit else 1


if __name__ == "__main__":
    sys.exit(main())
