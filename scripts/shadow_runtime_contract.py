# -*- coding: utf-8 -*-
"""B · P1 影子回放：比对 dgtf_runtime 与 dgtf_v2.contracts 的契约判决。

目的
----
证明 `packages/dgtf_runtime` 的最小契约校验与生产契约层
（`dgtf_engine/dgtf_v2/contracts.py`）**同口径**；至少满足单向蕴含：

    生产契约接受  ⇒  runtime 必须接受

反向不要求（runtime 是子集；例如它额外校验 tension.score ∈ [0,1]）。

用法
----
    python scripts/shadow_runtime_contract.py                # 20 份 packed + 内置夹具
    python scripts/shadow_runtime_contract.py --limit 50 --verbose
    python scripts/shadow_runtime_contract.py --json tmp/shadow.json

退出码：0 = 全部一致；1 = 有违例或夹具预期不符。
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _p in (ROOT, ROOT / "packages", ROOT / "dgtf_engine"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from dgtf_runtime import RuntimeContractError, validate_stage  # noqa: E402
from dgtf_v2.contracts import (ContractViolation, LayerResult,  # noqa: E402
                               LayerState, validate_result, LAYER_CONTRACTS)

STAGES = ("0", "1", "both", "all")


def artifacts_for(stage: str, view: dict) -> dict:
    """把真实 packed view / 夹具映射成同时满足两套字段名的产物。"""
    v = view or {}
    if stage == "0":
        aspects = v.get("aspect_map") or v.get("aspects") or []
        return {"aspects": aspects, "aspect_map": aspects,
                "suspensions": v.get("suspensions") or [],
                "probe_queue": v.get("probes") or v.get("probe_queue") or [],
                "novelty_curve": v.get("novelty_curve") or []}
    if stage == "1":
        answers = v.get("answers") or v.get("answer_set") or []
        return {"answers": answers, "answer_set": answers,
                "coverage": v.get("coverage", 0.0),
                "abstentions": v.get("abstentions") or [],
                "citations": v.get("citations") or [],
                "debt_set": v.get("debt_set") or v.get("deferred") or []}
    if stage == "both":
        graph = v.get("argument_graph") or {}
        defeated = v.get("defeated") or list(graph.get("defeated") or [])
        undecided = v.get("undecided") or list(graph.get("undecided") or [])
        if not defeated:
            defeated = [str(a.get("tension") or "")
                        for a in (v.get("adjudications") or [])
                        if isinstance(a, dict) and a.get("tension")]
        if not undecided:
            undecided = [str(t.get("desc") if isinstance(t, dict) else t)
                         for t in (v.get("threads") or [])]
        graph = graph or {"defeated": defeated, "undecided": undecided,
                          "synthesis": v.get("synthesis") or ""}
        claims = (v.get("claims")
                  or list(graph.get("defeated") or [])
                  + list(graph.get("undecided") or []))
        return {"claims": claims, "defeated": defeated,
                "undecided": undecided, "score": 0.5,
                "synthesis": v.get("synthesis") or "",
                "argument_graph": graph,
                "tension_set": v.get("tension_set") or []}
    return {"decision": v.get("decision") or "",
            "actions": v.get("actions") or [],
            "not_do": v.get("not_do") or [],
            "residual_risks": v.get("residual_risks") or [],
            "provenance": v.get("provenance") or [],
            "confidence": v.get("confidence", 0.0)}


def judge(stage: str, artifacts: dict) -> tuple[bool, str]:
    """返回 (生产契约是否接受, runtime 是否接受, 原因)。"""
    contract_ok = True
    runtime_ok = True
    why = ""
    try:
        validate_result(
            LAYER_CONTRACTS[stage],
            LayerResult(entry=stage, artifacts=artifacts,
                        state=LayerState(entry=stage), calls=0, tokens=0))
    except ContractViolation as exc:
        contract_ok = False
        why = "contracts: %s" % exc
    except Exception as exc:  # noqa: BLE001
        contract_ok = False
        why = "contracts-error: %s" % exc
    try:
        validate_stage(stage, artifacts)
    except RuntimeContractError as exc:
        runtime_ok = False
        why = (why + " | " if why else "") + "runtime: %s" % exc
    return contract_ok, runtime_ok, why


def fixtures() -> list[tuple[str, str, dict, bool, bool]]:
    """(name, stage, artifacts, expected_contracts, expected_runtime)"""
    good0 = {"aspects": ["a"], "aspect_map": ["a"], "suspensions": [],
             "probe_queue": [], "novelty_curve": []}
    good1 = {"answers": [{"label": "decidable", "text": "t",
                          "citations": ["c"]}], "answer_set": [], "coverage": 1.0,
             "abstentions": [], "citations": [], "debt_set": []}
    good1["answer_set"] = good1["answers"]
    goodb = {"claims": ["x"], "defeated": ["x"], "undecided": ["y"],
             "score": 0.5, "synthesis": "s",
             "tension_set": ["x"],
             "defeated_claims": ["x"],
             "argument_graph": {"defeated": ["x"], "undecided": ["y"],
                                "synthesis": "s"}}
    gooda = {"decision": "d",
             "actions": [{"owner": "o", "deadline": "d",
                          "acceptance": "a", "rollback": "r"}],
             "not_do": ["n"], "residual_risks": ["r"], "provenance": ["p"],
             "confidence": 0.5}
    bad1 = dict(good1, answers=[{"label": "decidable", "text": "t"}],
                answer_set=[{"label": "decidable", "text": "t"}])
    badb = dict(goodb)
    badb.pop("defeated")
    badb["argument_graph"] = {"undecided": [], "synthesis": "s"}
    bada = dict(gooda, not_do=[])
    return [
        ("0-valid", "0", good0, True, True),
        ("0-empty-aspects", "0", dict(good0, aspects=[], aspect_map=[]),
         False, False),
        ("1-valid", "1", good1, True, True),
        ("1-decidable-no-citation", "1", bad1, False, False),
        ("both-valid", "both", goodb, True, True),
        ("both-missing-defeated", "both", badb, False, False),
        ("both-score-out-of-range", "both", dict(goodb, score=1.5),
         True, False),
        ("all-valid", "all", gooda, True, True),
        ("all-missing-not-do", "all", bada, False, False),
    ]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="runtime ↔ contracts 影子回放")
    ap.add_argument("--glob", default="docs/dry_evidence/*.packed.json")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--json", default="")
    a = ap.parse_args(argv)

    problems: list[str] = []
    rows: list[dict] = []

    for name, stage, art, exp_c, exp_r in fixtures():
        c_ok, r_ok, why = judge(stage, art)
        ok = (c_ok == exp_c and r_ok == exp_r)
        rows.append({"kind": "fixture", "name": name, "stage": stage,
                     "contracts": c_ok, "runtime": r_ok, "ok": ok,
                     "why": why})
        if not ok:
            problems.append("fixture %s: contracts=%s runtime=%s (%s)"
                            % (name, c_ok, r_ok, why))

    files = sorted(glob.glob(str(ROOT / a.glob)))[:max(0, a.limit)]
    checked = implied = 0
    weaker = 0
    for f in files:
        try:
            data = json.loads(Path(f).read_text(encoding="utf-8",
                                                errors="replace"))
        except Exception as exc:  # noqa: BLE001
            problems.append("packed load failed %s: %s" % (f, exc))
            continue
        views = data.get("views") or {}
        for stage in STAGES:
            if stage not in views:
                continue
            checked += 1
            art = artifacts_for(stage, views.get(stage))
            c_ok, r_ok, why = judge(stage, art)
            row = {"kind": "packed", "name": Path(f).name, "stage": stage,
                   "contracts": c_ok, "runtime": r_ok,
                   "ok": (not c_ok) or r_ok, "why": why}
            rows.append(row)
            if c_ok and r_ok:
                implied += 1
            elif (not c_ok) and r_ok:
                weaker += 1
            elif c_ok and not r_ok:
                problems.append("packed %s stage=%s: contracts 接受但 runtime 拒绝 (%s)"
                                % (Path(f).name, stage, why))
            if a.verbose:
                print("%-52s %-4s contracts=%-5s runtime=%-5s %s"
                      % (Path(f).name[:52], stage, c_ok, r_ok, why[:80]))

    summary = {
        "fixtures": len([r for r in rows if r["kind"] == "fixture"]),
        "packed_files": len(files),
        "packed_stage_cases": checked,
        "both_accept": implied,
        "runtime_weaker": weaker,
        "problems": problems,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if a.json:
        Path(a.json).write_text(json.dumps({"summary": summary, "rows": rows},
                                           ensure_ascii=False, indent=1),
                                encoding="utf-8")
    if problems:
        print("FAIL: %d problem(s)" % len(problems))
        for p in problems[:10]:
            print(" -", p)
        return 1
    print("PASS: fixtures + packed 单向蕴含一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
