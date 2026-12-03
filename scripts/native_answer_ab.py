# -*- coding: utf-8 -*-
"""Production answer A/B sample: historical packed answer vs native LLM run.

Run with --run to spend real API calls; without --run only selects the pack.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _tokens(text: str) -> set:
    s = str(text or "")
    return set(re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]", s))


def _find_pack(pattern: str = "") -> tuple[Path, dict]:
    files = sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                   key=os.path.getmtime, reverse=True)
    for f in files:
        if pattern and pattern not in Path(f).name:
            continue
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
        except Exception:
            continue
        ans = d.get("answer_summary") or {}
        a = str(ans.get("answer") or "")
        if not d.get("question") or len(a) < 200:
            continue
        return Path(f), d
    raise SystemExit("no suitable production pack")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", default="")
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args(argv)
    f, d = _find_pack(a.pack)
    q = str(d.get("question") or "")
    ans = dict(d.get("answer_summary") or {})
    prod_answer = str(ans.get("answer") or "")
    out = {"schema": "meta_dgtf.native.answer_ab.v1",
           "pack": f.name, "question": q[:500],
           "production": {"answer": prod_answer[:5000],
                          "chars": len(prod_answer),
                          "answer_ready": bool(ans.get("answer_ready")),
                          "quality": ans.get("answer_quality"),
                          "route": d.get("route"),
                          "usage": d.get("usage")}}
    if a.run:
        from dgtf_app import llm_credentials as lc
        lc.apply_env()
        from dgtf_engine.sa.native import run_native
        from dgtf_engine.sa.native.executor import LLMLayerExecutor
        t0 = time.time()
        native = run_native(
            q, ctx={"route": ["0", "1", "both", "all"],
                    "run_id": "native-ab-r7", "max_steps": 7,
                    "max_calls": 10, "max_tokens": 30000},
            executor=LLMLayerExecutor(),
            root=ROOT / "dgtf_memory" / "native" / "ab_r7")
        na = str(native.get("answer") or "")
        closure = dict(native.get("closure") or {})
        out["native"] = {
            "status": native.get("status"), "ok": native.get("ok"),
            "answer": na[:5000], "chars": len(na),
            "closure_keys": sorted(closure.keys()),
            "closure_complete": all(closure.get(k) for k in (
                "decision", "actions", "not_do", "residual_risks",
                "provenance")),
            "steps": native.get("steps"),
            "elapsed_s": round(time.time() - t0, 1),
            "memory": native.get("memory"),
            "trace_actions": [(x.get("layer"), x.get("action"))
                              for x in (native.get("layer_scheduler", {})
                                         .get("trace") or [])],
            "frames_root_done": bool((native.get("frames") or {}).get("root_done")),
        }
        pt, nt = _tokens(prod_answer), _tokens(na)
        out["overlap"] = {
            "jacard_tokens": round(len(pt & nt) / max(1, len(pt | nt)), 4),
            "prod_chars": len(prod_answer), "native_chars": len(na)}
    p = ROOT / "docs" / "reports" / "native_answer_ab_r7.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "production"},
                     ensure_ascii=False, indent=1)[:3000])
    print("production chars", out["production"]["chars"],
          "ready", out["production"]["answer_ready"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
