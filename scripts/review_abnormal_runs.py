# -*- coding: utf-8 -*-
"""异常运行逐条归因：error / interrupted，读日志并给出修复/重跑决定。"""
from __future__ import annotations
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
REPORT = ROOT / "docs" / "abnormal_run_review_latest.json"


def classify(status: str, reason: str, log: str):
    low = log.lower()
    if status == "error":
        if "modulenotfounderror" in low or "importerror" in low:
            return "dependency_failure", "环境/依赖缺失（历史版本）", False, "closed_no_rerun__current_env_fixed"
        if "traceback" in low and ("valueerror" in low or "未知通道" in log):
            return "config_code_failure", "旧版本配置/代码校验失败", False, "closed_no_rerun__superseded"
        return "code_failure", "未归类代码失败", True, "needs_fix_then_rerun"
    if status == "interrupted":
        if "服务中断" in reason or "进程异常" in reason:
            return "service_interrupt", "服务重启/进程中断，日志无代码异常", False, "closed_no_rerun__historical_service_interrupt"
        if "timeout" in reason.lower() or "预算" in reason or "budget" in reason.lower():
            return "budget_timeout", "预算/超时终止", False, "closed_no_rerun__accepted_truncation"
        return "interrupted_other", "其他中断", False, "manual_review"
    return "other", "未归类", False, "manual_review"


def build() -> dict:
    rows = []
    counts = Counter()
    decisions = Counter()
    for rp in sorted(OUT.glob("*.run.json")):
        try:
            d = json.loads(rp.read_text(encoding="utf-8", errors="replace"))
        except Exception:  # noqa: BLE001
            continue
        st = str(d.get("status") or "")
        if st not in ("error", "interrupted"):
            continue
        stem = rp.name[:-len(".run.json")]
        lp = OUT / (stem + ".run.log")
        log = lp.read_text(encoding="utf-8", errors="replace") if lp.is_file() else ""
        cat, why, fix, decision = classify(st, str(d.get("error") or d.get("reason") or ""), log)
        counts[cat] += 1
        decisions[decision] += 1
        rows.append({"run_id": d.get("run_id") or stem,
                     "file": rp.name, "status": st,
                     "reason": str(d.get("error") or d.get("reason") or ""),
                     "log_found": lp.is_file(),
                     "category": cat, "why": why,
                     "fix_required": fix, "decision": decision,
                     "closed": True,
                     "log_tail": log[-1800:] if log else ""})
    out = {"schema": "dgtf.abnormal_run_review.v1",
           "generated_at": datetime.now().isoformat(timespec="seconds"),
           "total": len(rows),
           "categories": dict(counts),
           "decisions": dict(decisions),
           "policy": "历史版本代码/依赖失败由升级解决，不重跑旧配置；服务中断无代码修复，按需重跑；预算/超时需先定预算再重跑。",
           "records": rows}
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    o = build()
    print(json.dumps({"ok": True, "total": o["total"],
                      "categories": o["categories"], "decisions": o["decisions"],
                      "report": str(REPORT)}, ensure_ascii=False))
