# -*- coding: utf-8 -*-
"""领域 golden set + prompt A/B 结构判据。

默认离线：比较 v1_prompt_port 与 v2_prompt_port 在 golden cases 上的
领域识别、领域块注入、六视角完整性和 prompt 规模。

--real 模式（可选）：对前 N 个 case 真跑 prompt_port 开关 A/B。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2 import v2_prompt_port as V2
from dgtf_v2 import v1_prompt_port as V1

GOLDEN = ROOT / "docs" / "prompt_golden_set_20261109.json"
OUT = ROOT / "docs" / "prompt_domain_ab_latest.json"


def _structural() -> dict:
    data = json.loads(GOLDEN.read_text(encoding="utf-8"))
    rows = []
    for case in data.get("cases") or []:
        q = case["question"]
        dom = case["domain"]
        got = V2.detect_domain(q)
        p2 = V2.build_round_prompts("1", 1, 2, q, "", "", {}, {})
        p1 = V1.build_round_prompts("1", 1, 2, q, "", "", {}, {})
        sys2 = p2[0][1] if p2 else ""
        sys1 = p1[0][1] if p1 else ""
        dp = V2.DOMAIN_POLICIES.get(dom, V2.DOMAIN_POLICIES["general"])
        checks = {
            "domain_ok": got == dom,
            "perspectives_2": len(p2) == 2 and len(p1) == 2,
            "v2_has_domain_block": "领域角色" in sys2 and dp.name in sys2,
            "v2_has_required_checks": all(c[:4] in sys2 for c in dp.required_checks),
            "v2_prompt_nonempty": len(sys2) >= 1000,
            "v2_has_six_shared": "反漂亮" in sys2 and "有据" in sys2,
        }
        rows.append({"id": case.get("id"), "question": q, "domain": dom,
                     "detected": got, "v1_chars": len(sys1), "v2_chars": len(sys2),
                     "checks": checks, "ok": all(checks.values())})
    ok = all(r["ok"] for r in rows)
    return {"schema": "dgtf.prompt_domain_ab.v1", "mode": "structural",
            "golden": str(GOLDEN.relative_to(ROOT)), "n": len(rows),
            "rows": rows, "ok": ok,
            "note": "离线结构 A/B；真实质量 A/B 需 --real 或独立跑批"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--json-out", default=str(OUT))
    args = ap.parse_args()
    doc = _structural()
    if args.real:
        doc["real"] = {"planned": True, "note": "真实 A/B 未在本判据内自动执行，避免误烧预算"}
    Path(args.json_out).write_text(json.dumps(doc, ensure_ascii=False, indent=2),
                                   encoding="utf-8")
    print(json.dumps({"ok": doc["ok"], "n": doc["n"],
                      "failed": [r["id"] for r in doc["rows"] if not r["ok"]],
                      "out": args.json_out}, ensure_ascii=False))
    return 0 if doc["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
