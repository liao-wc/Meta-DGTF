# -*- coding: utf-8 -*-
"""真实验收：WorkBuddy 网页发送 + DeepSeek 网页兜底接力。"""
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
    # 工具链：让 workbuddy_web 先试，失败/不可读时接力其它 chat 后端
    ctx = {"prefer_backend": "workbuddy_web", "web_wait_s": 8, "allow_relay": True}
    events = []
    t0 = time.time()
    out = bd.dispatch("请只回复 RELAY_OK 九个字符", ctx, reg, emit=events.append)
    print("elapsed=%.1fs ok=%s backend=%s stop=%s" % (
        time.time() - t0, out["ok"], out["backend"], out["stop_reason"]))
    print("answer=%r" % str(out.get("answer") or "")[:200])
    print("meta=", out.get("meta"))
    for a in out["attempts"]:
        print("attempt:", a)
    for e in events:
        if e.get("type", "").startswith("dispatch_relay"):
            print("event:", e)
    hit = "RELAY_OK" in str(out.get("answer") or "")
    print("[结果]", "PASS" if out["ok"] and hit else "FAIL")
    return 0 if out["ok"] and hit else 1


if __name__ == "__main__":
    sys.exit(main())
