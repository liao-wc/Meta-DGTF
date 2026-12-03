# -*- coding: utf-8 -*-
"""Native takeover traffic sample through the full SA pipeline.

Requires the App LLM credentials; run with --run to spend one native run.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--task", default="请做深度研究并给出完整报告：DGTF 三平面架构分别是什么？")
    ap.add_argument("--out", default="docs/reports/app_native_takeover_r16.json")
    ap.add_argument("--policy", default="takeover")
    a = ap.parse_args(argv)
    task = str(a.task)
    if not a.run:
        print("dry select only:", task)
        return 0
    from dgtf_app import llm_credentials as lc
    lc.apply_env()
    from dgtf_engine.sa import backend_dispatch as bd
    from dgtf_engine.sa import arch as dgtf_arch

    class B(bd.BackendPort):
        kind = bd.KIND_CHAT
        name = "remote"

        def available(self, ctx):
            return True, ""

        def run(self, task, ctx, emit=None):
            return bd.BackendResult(True, answer="fallback")

    reg = bd.BackendRegistry()
    reg.register(B())
    root = ROOT / "dgtf_memory" / "native" / "takeover_traffic"
    root.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    out = dgtf_arch.run(
        task, ctx={"run_id": "native-takeover-traffic",
                   "native_policy": str(a.policy),
                   "permission": "read-only", "allow_web": False,
                   "root": str(root)},
        registry=reg, root=root)
    arch = out.get("arch") or {}
    eng = arch.get("engine") or {}
    nat = arch.get("native") or {}
    summary = {
        "schema": "meta_dgtf.native.takeover_traffic.v1",
        "task": task, "ok": bool(out.get("ok")),
        "engine": eng.get("name"), "backend": out.get("backend"),
        "answer_chars": len(str(out.get("answer") or "")),
        "elapsed_s": round(time.time() - t0, 1),
        "native": {"control_plane": nat.get("control_plane"),
                   "quality": nat.get("quality"),
                   "frames_root_done": (nat.get("frames") or {}).get("root_done")},
        "audit": (arch.get("audit") or {}).get("status"),
        "published": bool((arch.get("publication") or {}).get("published")),
        "decision_why": (arch.get("decision") or {}).get("why"),
    }
    p = ROOT / a.out
    p.write_text(json.dumps(summary, ensure_ascii=False, indent=1),
                 encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
