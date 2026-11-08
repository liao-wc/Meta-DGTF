# -*- coding: utf-8 -*-
"""B 彻底收口 A/B：legacy V1 路径 vs V2 standalone。"""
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
BASE = ROOT / "dgtf_config.yaml"
OUT = ROOT / "docs" / "v2_b_closure_ab_latest.json"
CASES = [
    ("环境", "欧盟机构称几乎确定2026年全球升温超1.5°C，这对气候治理意味着什么？请给出机制、风险、可证伪条件与评估指标。"),
    ("哲学", "AI 治理应如何从中国古代经典寻找思想资源？请给出原则、风险与证伪条件。"),
    ("历史", "2026 北京公众考古季的考古发现对理解汉晋时期北京地区有何意义？请给出证据边界与证伪条件。"),
]


def _run(mode: str, domain: str, question: str) -> dict:
    import yaml
    cfg = copy.deepcopy(yaml.safe_load(BASE.read_text(encoding="utf-8")))
    v2 = cfg.setdefault("scheduler", {}).setdefault("v2", {})
    if mode == "standalone":
        v2["standalone_native"] = True
        v2["execution_plane"] = "native"
    else:
        v2["standalone_native"] = False
        v2["execution_plane"] = "adapter"
    d = ROOT / "_audit_tmp" / "v2_b_closure" / (mode + "_" + domain)
    d.mkdir(parents=True, exist_ok=True)
    for f in list(d.glob("*.packed.json")):
        try:
            f.unlink()
        except OSError:
            pass
    cfg.setdefault("output", {})["save_dir"] = str(d.relative_to(ROOT))
    cpath = d / "config.yaml"
    cpath.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    before = {p.name for p in d.glob("*.packed.json")}
    cmd = [sys.executable, "-u", str(ENGINE), "-c", str(cpath),
           "--mode", "B", "--rounds", "1", "--max-minutes", "2",
           "--max-tokens", "6000", "--web", "off", "--thinking", "off",
           "--quiet", question]
    env = dict(os.environ)
    env.update({"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
                "PYTHONPATH": str(ROOT) + os.pathsep + str(ROOT / "dgtf_engine")})
    r = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=240)
    packs = sorted(d.glob("*.packed.json"), key=lambda p: p.stat().st_mtime)
    pack = next((p for p in reversed(packs) if p.name not in before), None)
    if pack is None:
        return {"mode": mode, "domain": domain, "ok": False, "rc": r.returncode,
                "error": (r.stderr or r.stdout or "")[-1200:]}
    data = json.loads(pack.read_text(encoding="utf-8"))
    q = data.get("quality") or {}
    a = str((q.get("answer_summary") or {}).get("answer") or "")
    v2x = data.get("v2_execution") or {}
    return {
        "mode": mode, "domain": domain, "ok": r.returncode == 0, "rc": r.returncode,
        "pack": str(pack.relative_to(ROOT)), "execution_plane": data.get("execution_plane"),
        "layer_executor": v2x.get("layer_executor"), "v2_note": v2x.get("note"),
        "calls": data.get("llm_calls"), "tokens": data.get("llm_tokens"),
        "answer_source": q.get("answer_source"),
        "answer_quality": q.get("answer_quality"),
        "answer_ready": q.get("answer_ready"), "answer_chars": len(a),
        "answer_head": a[:500],
        "audit_missing": ((data.get("v2_answer") or {}).get("answer_audit") or {}).get("missing") or [],
    }


def main() -> int:
    runs = []
    for domain, question in CASES:
        for mode in ("legacy", "standalone"):
            runs.append(_run(mode, domain, question))
    pairs = []
    for domain, _ in CASES:
        a = next((x for x in runs if x.get("domain") == domain and x.get("mode") == "legacy"), {})
        b = next((x for x in runs if x.get("domain") == domain and x.get("mode") == "standalone"), {})
        pairs.append({
            "domain": domain, "legacy": a, "standalone": b,
            "checks": {
                "both_ok": bool(a.get("ok") and b.get("ok")),
                "standalone_executor": b.get("layer_executor") == "v2_standalone",
                "standalone_source": b.get("answer_source") == "v2_composer",
                "standalone_contract": not bool(b.get("audit_missing")),
                "quality_not_worse": (b.get("answer_quality") or "unverified") == (a.get("answer_quality") or "unverified"),
                "answer_not_empty": int(b.get("answer_chars") or 0) > 120,
                # 允许 standalone 为契约完整多付成本，但不得超过 legacy 2 倍
                "tokens_not_higher": int(b.get("tokens") or 0) <= int(a.get("tokens") or 10**9) * 2.0,
            },
        })
    doc = {"schema": "dgtf.v2_b_closure_ab.v1",
           "ts": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
           "cases": [{"domain": d, "question": q} for d, q in CASES],
           "pairs": pairs,
           "checks": {"all_pairs_ok": all(all(p["checks"].values()) for p in pairs),
                      "all_standalone": all(p["standalone"].get("layer_executor") == "v2_standalone" for p in pairs),
                      "all_contract": all(not bool(p["standalone"].get("audit_missing")) for p in pairs)},
           }
    doc["ok"] = all(doc["checks"].values())
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(doc, ensure_ascii=False, indent=2))
    return 0 if doc["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
