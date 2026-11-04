# -*- coding: utf-8 -*-
"""道审 v0（零云）：把 DGTF 宪章规则实际落到近期产物上。

能力边界：
- 能对“结构性强违规”行使否决（例如出现 dao_score、charter hash 不一致）；
- 对“过早闭合/张力被压平”只告警，交人类复核；
- 不生成“道分”，不替代人的最终裁决。
"""
from __future__ import annotations

import argparse
import glob
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
sys.path.insert(0, str(ROOT / "dgtf_engine" / "dgtf_v2"))

from dgtf_v2.charter import charter_hash, load as charter_load  # noqa: E402
from dgtf_v2.ontology import build_report  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from dao_veto import active_packs  # noqa: E402

OUT = ROOT / "docs" / "dao_audit"


def _d(x) -> dict:
    return x if isinstance(x, dict) else {}


def _hard_violations(rep: dict, charter: dict) -> list:
    v = []
    if _d(rep.get("dao")).get("score") is not None:
        v.append("R7: dao 出现 score（道被压成分数）")
    if "dao_score" in json.dumps(rep, ensure_ascii=False):
        v.append("R7: 出现 dao_score 字面量")
    if rep.get("charter_version") != charter.get("version"):
        v.append("R8: charter_version 不一致")
    return v


def _semantic_signals(pack: dict) -> dict:
    """语义告警（v0）：过早 all / 张力被压平。只告警，不自动否。"""
    views = _d(pack.get("views"))
    both = _d(views.get("both"))
    threads = len(both.get("threads") or [])
    adj = len(both.get("adjudications") or [])
    ac = _d(pack.get("all_closure"))
    residual = len(ac.get("residual_risks") or [])
    not_do = len(ac.get("not_do") or [])
    actions = len(ac.get("actions") or [])
    decision = bool(str(ac.get("decision") or "").strip())
    sig = []
    if both.get("entered") and threads > 0 and adj == 0 and residual == 0 \
            and not_do == 0 and actions > 0:
        sig.append("premature_all_candidate")
    if both.get("entered") and threads > 0 and decision and residual == 0 \
            and not_do == 0 and adj == 0:
        sig.append("tension_flattened_candidate")
    return {"signals": sig, "threads": threads, "adjudications": adj,
            "residual_risks": residual, "not_do": not_do, "actions": actions,
            "note": "启发式告警；是否否决由人/道审决定"}


def _questions(reports: list) -> list:
    zero_unclassified = sum(1 for r in reports if "unclassified_zero" in
                            _d(r.get("zero")).get("categories", []))
    tension_flat = sum(1 for r in reports
                       if _d(r.get("tension")).get("both_entered")
                       and int(_d(r.get("tension")).get("unresolved_kept") or 0) == 0)
    closure_candidate = sum(1 for r in reports
                            if _d(r.get("integration")).get("mode") == "closure_candidate")
    falsifiability_weak = sum(1 for r in reports
                              if not _d(r.get("falsifiability")).get("has_reversal_conditions"))
    return [
        {"q": "当前指标是否在遮蔽问题？", "answer": "pending_human",
         "signal": {"closure_candidate": closure_candidate}},
        {"q": "EML 是否只在优化自己？", "answer": "pending_human"},
        {"q": "当前闭合是否过早？", "answer": "warnings" if closure_candidate else "none",
         "signal": {"closure_candidate": closure_candidate}},
        {"q": "0 是否被当成失败？", "answer": "warnings" if zero_unclassified else "none",
         "signal": {"unclassified_zero": zero_unclassified}},
        {"q": "& 是否被强行消解？", "answer": "warnings" if tension_flat else "none",
         "signal": {"both_entered_but_no_tension": tension_flat}},
        {"q": "all 是否只是清空 leftover？", "answer": "warnings" if closure_candidate else "none",
         "signal": {"closure_candidate": closure_candidate}},
        {"q": "模型是否已变成新教条？", "answer": "pending_human"},
        {"q": "本轮是否允许被质疑/回退？", "answer": "pending_human",
         "signal": {"falsifiability_weak": falsifiability_weak}},
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--latest", type=int, default=10)
    ap.add_argument("--json", default="docs/dao_audit/dao_audit_latest.json")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    charter = charter_load()
    fs = sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                key=lambda p: Path(p).stat().st_mtime, reverse=True)[:max(1, a.latest)]
    reports, packs = [], []
    for f in fs:
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
        r = build_report(d)
        r["pack"] = Path(f).name
        reports.append(r)
        packs.append(Path(f).name)
        r["semantic_signals"] = _semantic_signals(d)
    violations = []
    for r in reports:
        for v in _hard_violations(r, charter):
            violations.append({"pack": r.get("pack"), "violation": v})
    active = active_packs()
    vetoed_latest = [p for p in packs if p in active]
    veto = bool(violations) or bool(vetoed_latest)
    qs = _questions(reports)
    sem = [{"pack": r.get("pack"), **r.get("semantic_signals", {})}
           for r in reports if (r.get("semantic_signals") or {}).get("signals")]
    out = {"schema": "dgtf.dao_audit.v0", "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
           "charter_hash": charter_hash(), "charter_version": charter["version"],
           "n": len(reports), "packs": packs,
           "questions": qs, "hard_violations": violations,
           "semantic_signals": sem,
           "semantic_veto_ready": bool(sem),
           "active_vetoes": sorted(active), "vetoed_latest": vetoed_latest,
           "veto": veto,
           "verdict": ("VETO" if veto else "NO_HARD_VETO"),
           "note": "v0 只能结构性命否；语义性“过早闭合/张力压平”仅告警，待人类复核"}
    OUT.mkdir(parents=True, exist_ok=True)
    p = ROOT / a.json
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    md = ["# 道审 v0（" + out["ts"] + "）", "",
          "- charter: " + out["charter_version"] + " / " + out["charter_hash"][:12],
          "- 样本: " + str(out["n"]) + " 份",
          "- 结论: **" + out["verdict"] + "**", "",
          "## 八问", ""]
    for q in qs:
        md.append("- " + q["q"] + " → " + q["answer"])
    md += ["", "## 边界", "", out["note"], ""]
    (OUT / "dao_audit_latest.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps({"n": len(reports), "veto": veto, "vetdict": out["verdict"],
                      "vetoed_latest": vetoed_latest,
                      "semantic_signals_n": len(sem),
                      "hard_violations": violations[:3],
                      "questions": [q["answer"] for q in qs]},
                     ensure_ascii=False, indent=1)[:3000])
    print("out ->", p)
    if a.check and veto:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

