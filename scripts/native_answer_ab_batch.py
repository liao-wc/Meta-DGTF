# -*- coding: utf-8 -*-
"""Batch production answer A/B: answer_ready production packs vs native LLM."""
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
    return set(re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]", str(text or "")))


def _packs(limit: int) -> list:
    files = sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                   key=os.path.getmtime, reverse=True)
    out, seen = [], set()
    for f in files:
        if len(out) >= limit:
            break
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
        except Exception:
            continue
        q = str(d.get("question") or "")
        ans = dict(d.get("answer_summary") or {})
        a = str(ans.get("answer") or "")
        if not q or q in seen or len(a) < 200:
            continue
        if not bool(ans.get("answer_ready")):
            continue
        seen.add(q)
        out.append((Path(f), d, a))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=2)
    ap.add_argument("--run", action="store_true")
    a = ap.parse_args(argv)
    packs = _packs(a.limit)
    if not packs:
        raise SystemExit("no answer_ready packs")
    if not a.run:
        for f, d, ans in packs:
            print(f.name, str(d.get("question"))[:80], len(ans))
        return 0
    from dgtf_app import llm_credentials as lc
    lc.apply_env()
    from dgtf_engine.sa.native import run_native
    from dgtf_engine.sa.native import quality as native_quality
    from dgtf_engine.sa.native.executor import LLMLayerExecutor

    samples = []
    for f, d, prod_answer in packs:
        q = str(d.get("question") or "")
        t0 = time.time()
        native = run_native(
            q, ctx={"route": ["0", "1", "both", "all"],
                    "run_id": "native-ab-r8-" + f.stem[:24],
                    "max_steps": 7, "max_calls": 10, "max_tokens": 30000},
            executor=LLMLayerExecutor(),
            root=ROOT / "dgtf_memory" / "native" / "ab_r8")
        na = str(native.get("answer") or "")
        closure = dict(native.get("closure") or {})
        pt, nt = _tokens(prod_answer), _tokens(na)
        samples.append({
            "pack": f.name, "question": q[:500],
            "production": {"chars": len(prod_answer),
                           "answer_ready": True,
                           "answer": prod_answer[:5000],
                           "usage": d.get("usage")},
            "native": {"status": native.get("status"),
                       "ok": native.get("ok"),
                       "chars": len(na), "answer": na[:5000],
                       "closure_complete": all(closure.get(k) for k in (
                           "decision", "actions", "not_do", "residual_risks",
                           "provenance")),
                       "steps": native.get("steps"),
                       "elapsed_s": round(time.time() - t0, 1),
                       "frames_root_done": bool((native.get("frames") or {}).get("root_done"))},
            "jacard_tokens": round(len(pt & nt) / max(1, len(pt | nt)), 4),
            "quality": {"production": native_quality.score_pack(d),
                        "native": native_quality.score_native(native)},
        })
    out = {"schema": "meta_dgtf.native.answer_ab.batch.v1",
           "samples": samples}
    p = ROOT / "docs" / "reports" / "native_answer_ab_r9.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for s in samples:
        print(s["pack"][:60], "prod", s["production"]["chars"],
              "native", s["native"]["chars"],
              "closure", s["native"]["closure_complete"],
              "jaccard", s["jacard_tokens"], "s", s["native"]["elapsed_s"],
              "quality", s["quality"]["production"]["score"],
              s["quality"]["native"]["score"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
