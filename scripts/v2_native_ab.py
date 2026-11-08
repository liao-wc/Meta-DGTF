# -*- coding: utf-8 -*-
"""Phase 4：V2 执行平面 A/B 对照（adapter vs native）。

同一问题、同一预算、同一引擎，只改 scheduler.v2.execution_plane。
输出 docs/v2_native_ab_latest.json；不写生产 outputs。
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "dgtf_engine" / "dgtf_v2" / "engine" / "Meta-DGTF-V2.4.1.py"
BASE_CFG = ROOT / "dgtf_config.yaml"
OUT = ROOT / "docs" / "v2_native_ab_latest.json"
QUESTION = "如何理解创造与秩序的关系？"
RUNS = ("adapter", "native")


def _run(mode: str) -> dict:
    import yaml
    cfg = yaml.safe_load(BASE_CFG.read_text(encoding="utf-8"))
    cfg = copy.deepcopy(cfg)
    cfg.setdefault("scheduler", {}).setdefault("v2", {})["execution_plane"] = mode
    d = ROOT / "_audit_tmp" / "v2_ab" / mode
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*"):
        try:
            f.unlink()
        except OSError:
            pass
    cfg.setdefault("output", {})["save_dir"] = str(d.relative_to(ROOT))
    cpath = d / "config.yaml"
    cpath.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False),
                     encoding="utf-8")
    before = {p.name for p in d.glob("*.packed.json")}
    cmd = [sys.executable, "-u", str(ENGINE), "-c", str(cpath),
           "--mode", "B", "--rounds", "1", "--max-minutes", "2",
           "--max-tokens", "6000", "--web", "off", "--thinking", "off",
           "--quiet", QUESTION]
    env = dict(os.environ)
    env.update({"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
                "PYTHONPATH": str(ROOT) + os.pathsep + str(ROOT / "dgtf_engine")})
    r = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace",
                       timeout=240)
    packs = sorted(d.glob("*.packed.json"), key=lambda p: p.stat().st_mtime)
    pack = next((p for p in reversed(packs) if p.name not in before), None)
    if pack is None:
        return {"mode": mode, "rc": r.returncode, "ok": False,
                "error": (r.stderr or r.stdout or "")[-1200:]}
    data = json.loads(pack.read_text(encoding="utf-8"))
    q = data.get("quality") or {}
    a = q.get("answer_summary") or {}
    v2x = data.get("v2_execution") or {}
    return {
        "mode": mode, "rc": r.returncode, "ok": r.returncode == 0,
        "pack": str(pack), "execution_plane": data.get("execution_plane"),
        "layer_executor": v2x.get("layer_executor"),
        "order": v2x.get("order"), "rounds": v2x.get("rounds"),
        "calls": data.get("llm_calls"), "tokens": data.get("llm_tokens"),
        "answer_source": q.get("answer_source"),
        "answer_quality": q.get("answer_quality"),
        "answer_ready": q.get("answer_ready"),
        "answer_chars": len(str(a.get("answer") or "")),
        "audit_missing": ((data.get("v2_answer") or {}).get("answer_audit") or {}).get("missing") or [],
    }


def main() -> int:
    rows = [_run(m) for m in RUNS]
    doc = {"schema": "dgtf.v2_native_ab.v1",
           "ts": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
           "question": QUESTION, "runs": rows,
           "checks": {
               "both_ok": all(x.get("ok") for x in rows),
               "native_layer_executor": (rows[1].get("layer_executor") == "v2_native"),
               "adapter_layer_executor": (rows[0].get("layer_executor") == "v1_adapter"),
               "native_answer_source": (rows[1].get("answer_source") == "v2_composer"),
               "native_contract_complete": not bool(rows[1].get("audit_missing")),
               "quality_not_worse": (rows[1].get("answer_quality") or "unverified")
               == (rows[0].get("answer_quality") or "unverified"),
               "answer_not_empty": int(rows[1].get("answer_chars") or 0) > 120,
           }}
    doc["ok"] = all(doc["checks"].values())
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(doc, ensure_ascii=False, indent=2))
    return 0 if doc["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
