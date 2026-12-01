# -*- coding: utf-8 -*-
"""离线过程门审计（零 API）：用已存 pack 统计 process_ledger 达标与审计修复。

⚠ 口径（2026-11-15 修正）
------------------------
standard_all 是「四层（0/1/both/all）全部达标」的判据。fact 题按引擎调度通常只跑
0/1（both/all 不执行），它们的 standard_all 必然为 False、且会产生 empty_product
审计行——把它们计入四层分母会让批跑越多、比率越低（实测 0.49→0.43），
也会把「没跑过的层」误记成 unrepaired。

因此本审计按**路由作用域**统计：
- 四层包（route 含 both/all）：standard_all 比率 + 审计 unrepaired 行；
- fact-only 包（route 0/1）：用 0/1 层 fact_ok 统计（单独的 fact_ok 指标）。
输出 docs/process_gate_audit_20261025.json（同时保留 legacy 全局字段供对照）。
"""
from __future__ import annotations

import glob
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))

from dgtf_v2.process_ledger import build_ledger  # noqa: E402

OUT = ROOT / "docs" / "process_gate_audit_20261025.json"


def main() -> int:
    rows = []
    for f in sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                    key=os.path.getmtime):
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8",
                                             errors="replace"))
        except Exception:  # noqa: BLE001
            continue
        dt = d.get("decision_trace") or {}
        if not dt.get("question_type"):
            continue
        try:
            led = build_ledger(d)
        except Exception as e:  # noqa: BLE001
            rows.append({"file": os.path.basename(f), "error": str(e)})
            continue
        views = d.get("views") or {}
        aud = ((views.get("1") or {}).get("decidability_audit") or {})
        route = [str(x) for x in (d.get("route") or [])]
        # ★ 验收/诊断/探针产物不是生产任务：它们为空产物（both/all 未跑或干跑）
        #   会让四层 standard 与审计口径被污染（实测 13 个 empty_product 全来自
        #   「路由矩阵验收/访问契约验收」等夹具包）。
        import re as _re
        _name = os.path.basename(f)
        _calls = d.get("llm_calls")
        try:
            _calls_n = int(_calls) if _calls is not None else None
        except (TypeError, ValueError):
            _calls_n = None
        # 干跑/冒烟（llm_calls<=1）不是生产跑次：实测两份「零成本验证 / dry sanity」
        # 包 1 次调用、四层空产物，会把 unrepaired 行钉在 1-2 上。
        # 诊断/验收/探针产物不是生产跑次。除明确命名外，还覆盖本地
        # 自测常用短探针（队列恢复/只回答数字/统计项目根目录/版本探针等）；
        # 这些包四层产物为空或自指，计入会让 standard_all 比率被夹具污染。
        _fixture_hints = (
            r"(验收|自检|drysanity|patrol_|_probe|probe_|零成本验证|"
            r"队列恢复|只回答数字|统计项目根目录|版本探针|"
            r"成本字段验证|自反馈信号验证|一加一等于几只回答数字|"
            r"(?i:E2E|e2e))")
        fixture = bool(_re.search(_fixture_hints, _name)) or (
            _calls_n is not None and _calls_n <= 1)
        layers = led.get("layers") or {}
        fact_ok = bool((layers.get("0") or {}).get("fact_ok")
                       and (layers.get("1") or {}).get("fact_ok"))
        rows.append({
            "file": os.path.basename(f),
            "qtype": dt.get("question_type"),
            "route": route,
            "four_layer": ("both" in route or "all" in route),
            "fixture": fixture,
            "fact_ok": fact_ok,
            "standard_all": led.get("standard_all"),
            "notes": led.get("notes") or {},
            "layers_fail": [k for k, v in layers.items()
                            if not v.get("standard_ok")],
            "audit_bad": int(aud.get("bad") or 0),
            "audit_repaired": sum(1 for r in (aud.get("rows") or [])
                                  if isinstance(r, dict) and r.get("issue")
                                  and str(r.get("after")) != str(r.get("before"))),
        })

    good = [r for r in rows if "error" not in r]
    fact = [r for r in good if r.get("qtype") == "fact"]
    four = [r for r in good if r.get("four_layer") and not r.get("fixture")]
    fact_only = [r for r in fact if not r.get("four_layer")]

    _four_true = sum(1 for r in four if r.get("standard_all") is True)
    _fact_ok = sum(1 for r in fact_only if r.get("fact_ok"))
    _audit_unrepaired = sum(
        max(0, int(r.get("audit_bad") or 0) - int(r.get("audit_repaired") or 0))
        for r in four)

    summary = {
        "n_packs_with_trace": len(rows),
        "n_fixture_packs": sum(1 for r in rows if r.get("fixture")),
        "n_fact": len(fact),
        # —— 作用域内的正式指标（门禁使用）——
        "n_four_layer": len(four),
        "four_layer_standard_true": _four_true,
        "four_layer_standard_ratio": round(_four_true / len(four), 3) if four else 0.0,
        "four_layer_audit_unrepaired_rows": _audit_unrepaired,
        "n_fact_only": len(fact_only),
        "fact_only_ok": _fact_ok,
        "fact_only_ok_ratio": round(_fact_ok / len(fact_only), 3) if fact_only else 0.0,
        # —— legacy 全局字段（仅对照，不再作为门禁判据）——
        "all_standard_true": sum(1 for r in fact
                                 if r.get("standard_all") is True),
        "audit_repaired_rows": sum(r.get("audit_repaired") or 0 for r in fact),
        "audit_unrepaired_rows": sum(
            max(0, int(r.get("audit_bad") or 0) - int(r.get("audit_repaired") or 0))
            for r in fact),
        "waived_runs": sum(1 for r in fact
                           if (r.get("notes") or {}).get("closure_waived")),
        "fact_fail_layers": dict(Counter(
            l for r in fact if r.get("standard_all") is not True
            for l in (r.get("layers_fail") or []))),
        "rows": rows,
    }
    OUT.write_text(json.dumps(summary, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print("packs with trace:", summary["n_packs_with_trace"],
          "| fact:", summary["n_fact"])
    print("four-layer packs:", summary["n_four_layer"],
          "standard_all True:", summary["four_layer_standard_true"],
          "ratio:", summary["four_layer_standard_ratio"],
          "| audit unrepaired:", summary["four_layer_audit_unrepaired_rows"])
    print("fact-only packs:", summary["n_fact_only"],
          "fact_ok:", summary["fact_only_ok"],
          "ratio:", summary["fact_only_ok_ratio"])
    print("legacy: all_standard_true", summary["all_standard_true"],
          "audit_unrepaired", summary["audit_unrepaired_rows"])
    print("→", OUT)
    # ★ 过程门护栏（按路由作用域）：四层 standard 比率、四层审计未修复行、
    #   fact-only 的 0/1 层 fact_ok 覆盖率、 waived 上限。
    _checks = [
        ("fact packs >= 80", summary["n_fact"] >= 80),
        ("four-layer standard_all ratio >= 0.75",
         summary["four_layer_standard_ratio"] >= 0.75),
        ("four-layer audit unrepaired == 0",
         summary["four_layer_audit_unrepaired_rows"] == 0),
        ("fact-only fact_ok ratio >= 0.95",
         summary["fact_only_ok_ratio"] >= 0.95),
        ("waived runs <= 12", int(summary["waived_runs"]) <= 12),
    ]
    for _n, _ok in _checks:
        print(("PASS " if _ok else "FAIL ") + "guard: " + _n)
    if any(not ok for _n, ok in _checks):
        print("PROCESS GATE GUARD FAILED:",
              [n for n, ok in _checks if not ok])
        return 1
    print("PROCESS GATE GUARD PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
