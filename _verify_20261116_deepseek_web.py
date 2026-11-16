# -*- coding: utf-8 -*-
"""验收：DeepSeek 网页版后端真连一轮（复用已登录 Edge，零 API 成本）。"""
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
    b = reg.get("deepseek_web")
    print("available:", b.available({}))
    events = []
    t0 = time.time()
    out = bd.dispatch("请只回复 SA_WEB_OK 这七个字符，不要其他内容。",
                      {"backend": "deepseek_web"}, reg, emit=events.append)
    print("elapsed: %.1fs" % (time.time() - t0))
    print("ok=%s backend=%s stop=%s" % (out["ok"], out["backend"], out["stop_reason"]))
    print("answer=%r" % (out.get("answer") or "")[:300])
    for a in out["attempts"]:
        print("attempt:", a)
    for e in events:
        if e.get("type") == "deepseek_web":
            print("event:", {k: v for k, v in e.items() if k != "raw"})
    hit = "SA_WEB_OK" in str(out.get("answer") or "")
    print("\n[结果] %s" % ("PASS" if out["ok"] and hit else "FAIL"))
    return 0 if out["ok"] and hit else 1


if __name__ == "__main__":
    sys.exit(main())
