# -*- coding: utf-8 -*-
"""DSH 守卫：pending 提案逐条自审 / 复评 / 风险分级 / 落地判断。

只做可审计的分级，不擅自改源码：
- knowledge 提案：按 actionable / evaluate / observe 给出 verdict、风险、下一步。
- 非 knowledge 提案：按 triage category / priority / plan 判断自动修复候选。
- 结果写回每条提案的 self_review 字段，并输出 JSON + Markdown 报告。

真正自动修复仍由 DSH 守卫/Autopilot 的 _autofix_workflow 执行；本脚本只负责
逐条分析、风险清单和落地建议，避免把观察项直接当代码任务执行。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PDIR = ROOT / "dgtf_memory" / "dsh_proposals"
KNOW = ROOT / "dgtf_memory" / "agent_knowledge.jsonl"
DEF_JSON = ROOT / "docs" / "proposals_self_review_latest.json"
DEF_REPORT = ROOT / "docs" / "reports"


def _atomic_json(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp",
                               dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


def _kn_key(row: dict) -> str:
    raw = "|".join(str(row.get(k) or "") for k in ("title", "url", "query"))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _kn_fp(row: dict) -> str:
    raw = "|".join([_kn_key(row), str(row.get("triage") or ""),
                    str(row.get("action") or ""),
                    str(row.get("applicability") or "")])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _knowledge_rows() -> dict:
    out = {}
    try:
        for ln in KNOW.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                r = json.loads(ln)
            except Exception:
                continue
            if isinstance(r, dict):
                out[_kn_key(r)] = r
    except OSError:
        pass
    return out


def _review_knowledge(rec: dict, row: dict) -> dict:
    triage = str(row.get("triage") or rec.get("knowledge_triage") or "observe")
    title = str((rec.get("task") or {}).get("title") or "")
    if triage == "actionable":
        verdict = "needs_design_review"
        risk = "high"
        reason = ("可落地项涉及代码/主链路改动，当前提案只有方向，没有最小 diff、"
                  "回滚和 A/B 预算；必须先设计评审，不能直接自动落地")
        next_action = "人工/DSH 设计评审：给出最小 diff、回滚、对照实验与验收门槛"
        auto_fix = False
    elif triage == "evaluate":
        verdict = "needs_controlled_eval"
        risk = "medium"
        reason = ("评估项需要受控 A/B、样本量或外部数据；当前证据不足，"
                  "直接改代码会把评估结论当成事实")
        next_action = "先设计离线/受控 A/B，记录成本、质量与失败边界"
        auto_fix = False
    else:
        verdict = "keep_observe"
        risk = "low"
        reason = "观察项，尚无明确可执行改动；保持跟踪，达到触发条件再评估"
        next_action = "持续观察；出现新证据或版本变化时重新 triage"
        auto_fix = False
    return {
        "verdict": verdict,
        "risk": risk,
        "auto_fix": auto_fix,
        "reason": reason,
        "next_action": next_action,
        "triage": triage,
        "knowledge_url": str(row.get("url") or ""),
        "action": str(row.get("action") or ""),
    }


def _review_general(rec: dict) -> dict:
    tri = rec.get("triage") or {}
    cat = str(tri.get("category") or "other")
    prio = str(tri.get("priority") or "P2")
    plan = str(rec.get("plan") or "")
    safe = {"agent_runtime", "docs", "process_gap", "quality_signal",
            "verification"}
    if prio == "P0":
        return {"verdict": "human_p0", "risk": "high", "auto_fix": False,
                "reason": "P0 优先级，必须人工决策", "next_action": "人工确认范围与验收"}
    if cat in safe and len(plan) >= 80:
        return {"verdict": "auto_fix_candidate", "risk": "low", "auto_fix": True,
                "reason": "安全类别且方案包含验证步骤，可由自动修复工作流处理",
                "next_action": "交给 Autopilot/守卫自动修复并跑门禁"}
    return {"verdict": "human_review", "risk": "medium", "auto_fix": False,
            "reason": "类别/优先级/方案未达到自动修复门槛",
            "next_action": "人工确认后再执行"}


def _short(s: str, n: int = 180) -> str:
    return " ".join(str(s or "").split())[:n]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=str(DEF_JSON))
    ap.add_argument("--report-dir", default=str(DEF_REPORT))
    ap.add_argument("--close-observations", action="store_true",
                    help="把 verdict=keep_observe 的 knowledge 观察项标记 closed"
                         "（知识条目保留，triage 变化会生成新提案）")
    a = ap.parse_args(argv)
    know = _knowledge_rows()
    props = []
    for p in sorted(PDIR.glob("*.json")):
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        _st = str(rec.get("status") or "")
        _origin0 = str(rec.get("origin") or "")
        if (_st not in ("pending", "human_confirmation_required")
                and not (_st == "closed"
                         and _origin0 == "agent_daemon_knowledge")):
            continue
        origin = _origin0
        row = know.get(str(rec.get("knowledge_key") or ""))
        if origin == "agent_daemon_knowledge" and row:
            review = _review_knowledge(rec, row)
        elif origin == "agent_daemon_knowledge":
            review = {"verdict": "knowledge_missing", "risk": "low",
                      "auto_fix": False, "reason": "知识条目已移除，提案应关闭",
                      "next_action": "标记 superseded", "triage": ""}
        else:
            review = _review_general(rec)
        review["reviewed_at"] = time.time()
        review["source"] = origin or "general"
        hist = list(rec.get("self_reviews") or [])
        hist.append(dict(review))
        rec["self_reviews"] = hist[-8:]
        rec["self_review"] = review
        rec["reviewed_at"] = review["reviewed_at"]
        # ★ 观察项收口：knowledge observe 没有可执行动作，长期挂在 pending 会让
        #   「待人工确认」失真（审的是观察项，不是决策项）。仅显式传
        #   --close-observations 时收口，知识库条目原样保留，可复评。
        if (a.close_observations and origin == "agent_daemon_knowledge"
                and str(review.get("verdict") or "") == "keep_observe"
                and _st in ("pending", "human_confirmation_required")):
            rec["status"] = "closed"
            rec["closed_at"] = time.time()
            rec["closed_reason"] = ("keep_observe：观察项，无可执行动作；"
                                    "知识条目保留，triage 变化会重新提案")
            _st = "closed"
        _atomic_json(p, rec)
        props.append({"id": rec.get("id"),
                      "title": (rec.get("task") or {}).get("title") or "",
                      "origin": origin, "status": _st,
                      **review})
    counts = Counter(x.get("verdict") for x in props)
    risks = Counter(x.get("risk") for x in props)
    auto = [x for x in props if x.get("auto_fix")]
    high = [x for x in props if x.get("risk") in ("high", "medium")]
    _human_statuses = {"pending", "human_confirmation_required"}
    _active = [x for x in props
               if str(x.get("status") or "") in _human_statuses]
    _closed_obs = [x for x in props
                   if str(x.get("status") or "") == "closed"]
    # ★ 口径修正：human_confirmation_required / need_human 原来直接等于 pending
    #   数量，把「知识观察项」也算成人工确认项，读数虚高且误导巡检。现在只统计
    #   真正需要人工决策的 verdict；观察项走 --close-observations 收口。
    _human_gate = {"human_review", "human_p0", "needs_design_review"}
    _need_human = [x for x in props
                   if str(x.get("verdict") or "") in _human_gate]
    summary = {
        "ok": True, "ts": time.time(),
        "pending": len(_active),
        "reviewed_total": len(props),
        "closed_observations": len(_closed_obs),
        "human_confirmation_required": len(_need_human),
        "statuses": dict(Counter(x.get("status") for x in props)),
        "verdicts": dict(counts), "risks": dict(risks),
        "auto_fix_candidates": len(auto),
        "need_human": len(_need_human),
        "items": props,
    }
    out = Path(a.json_out)
    _atomic_json(out, summary)
    ts = time.strftime("%Y%m%d_%H%M")
    report = Path(a.report_dir) / ("proposals_self_review_" + ts + ".md")
    lines = [
        "# DSH 提案逐条自审与复评报告",
        "",
        "时间：%s" % time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "范围：全部 pending 提案",
        "",
        "## 汇总",
        "",
        "- 审查对象：%d（%s）" % (len(props), json.dumps(dict(Counter(x.get("status") for x in props)), ensure_ascii=False)),
        "- 自动修复候选：%d" % len(auto),
        "- 需人工确认：%d" % summary["need_human"],
        "- verdict：%s" % json.dumps(dict(counts), ensure_ascii=False),
        "- risk：%s" % json.dumps(dict(risks), ensure_ascii=False),
        "",
        "## 高风险 / 需人工确认清单",
        "",
        "| ID | 风险 | 结论 | 标题 | 原因 / 下一步 |",
        "|---|---|---|---|---|",
    ]
    for x in high:
        lines.append("| %s | %s | %s | %s | %s / %s |" % (
            x.get("id"), x.get("risk"), x.get("verdict"),
            _short(x.get("title"), 80), _short(x.get("reason"), 120),
            _short(x.get("next_action"), 100)))
    lines += ["", "## 全部 pending 逐条结果", "",
              "| ID | 来源 | triage | 风险 | 结论 | 自动修复 | 标题 |",
              "|---|---|---|---|---|---|---|"]
    for x in props:
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            x.get("id"), x.get("status"), x.get("source"), x.get("triage") or "-",
            x.get("risk"), x.get("verdict"),
            "是" if x.get("auto_fix") else "否",
            _short(x.get("title"), 100)))
    lines += ["", "## 分析口径", "",
              "- knowledge actionable：需要设计评审、最小 diff、回滚和实验预算，不能直接落地。",
              "- knowledge evaluate：需要受控 A/B 或额外证据；不能把评估结论当事实。",
              "- knowledge observe：保持观察，达到触发条件再评估。",
              "- 非 knowledge：按 P0/类别/方案完整性判断是否进入自动修复候选。",
              "- 本脚本不直接改源码；自动修复仍由守卫 Autopilot 工作流执行。",
              ""]
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(chr(10).join(lines), encoding="utf-8")
    print(json.dumps({"ok": True, "pending": summary["pending"],
                      "human_confirmation_required":
                          summary["human_confirmation_required"],
                      "reviewed_total": summary["reviewed_total"],
                      "closed_observations": summary["closed_observations"],
                      "auto_fix_candidates": len(auto),
                      "need_human": summary["need_human"],
                      "verdicts": dict(counts), "risks": dict(risks),
                      "json_out": str(out), "report": str(report)},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
