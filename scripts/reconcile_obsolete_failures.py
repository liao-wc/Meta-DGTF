# -*- coding: utf-8 -*-
"""Reconcile obsolete self-improve failures after deterministic advisory fix.

Usage:
  python scripts/reconcile_obsolete_failures.py --apply
"""
from __future__ import annotations
import argparse, json, shutil, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEM = ROOT / "dgtf_memory"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--include-goal-rounds", action="store_true")
    a = ap.parse_args()
    ts = time.strftime("%Y%m%d_%H%M%S")
    cp = MEM / "mission_critiques.jsonl"
    mdir = MEM / "super_agent_missions"
    if not cp.exists():
        print("missing critiques")
        return 1
    bak = MEM / "edit_backups" / ("before_critique_reconcile_" + ts)
    rows, changed = [], 0
    for line in cp.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except Exception:
            rows.append(line)
            continue
        _is_analysis = (row.get("assessment") == "failed"
                        and str(row.get("error")) == "step_not_done"
                        and str(row.get("goal") or "").lstrip().startswith("请分析以下失败任务"))
        _is_goal = (a.include_goal_rounds
                    and row.get("assessment") == "failed"
                    and str(row.get("goal") or "").lstrip().startswith("继续当前目标"))
        if _is_analysis or _is_goal:
            changed += 1
            row["assessment"] = "resolved"
            row["next_action"] = ("历史失败已由本地确定性自改进分析替代，不再计入失败"
                                  if _is_analysis else
                                  "历史目标轮失败，已由当前确定性目标轮替代，不再计入失败")
            row["reconciled_at"] = time.time()
            rows.append(json.dumps(row, ensure_ascii=False))
        else:
            rows.append(line)
    mchanged = 0
    for f in mdir.glob("*.json"):
        try:
            m = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        _is_analysis_m = (m.get("status") == "failed"
                          and (m.get("config") or {}).get("source") == "critique"
                          and str(m.get("error")) == "step_not_done"
                          and str(m.get("goal") or "").lstrip().startswith("请分析以下失败任务"))
        _is_goal_m = (a.include_goal_rounds
                      and m.get("status") == "failed"
                      and (m.get("config") or {}).get("source") == "goal"
                      and str(m.get("goal") or "").lstrip().startswith("继续当前目标"))
        if _is_analysis_m or _is_goal_m:
            mchanged += 1
            if a.apply:
                bak.mkdir(parents=True, exist_ok=True)
                shutil.copy2(f, bak / f.name)
                m["status"] = "cancelled"
                m["error"] = "superseded_by_deterministic_advisory"
                m["result"] = "历史自改进分析失败已由本地确定性分析替代"
                m["updated"] = time.time()
                f.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
    out = {"critiques": changed, "missions": mchanged, "applied": bool(a.apply)}
    if a.apply:
        bak.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cp, bak / cp.name)
        cp.write_text("\n".join(rows) + "\n", encoding="utf-8")
        out["backup"] = str(bak)
        (MEM / ("critique_reconcile_" + ts + ".json")).write_text(
            json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
