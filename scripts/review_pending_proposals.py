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
EVAL_REGISTER = ROOT / "docs" / "controlled_eval_register.json"


def _atomic_json(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp",
                               dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, ensure_ascii=False, indent=1)
        # Windows 上巡检/索引可能瞬时占用目标文件；短重试避免整轮自审中断。
        last = None
        for attempt in range(6):
            try:
                os.replace(tmp, path)
                last = None
                break
            except PermissionError as exc:
                last = exc
                time.sleep(0.05 * (attempt + 1))
        if last is not None:
            raise last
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


def _review_knowledge(rec: dict, row: dict, eval_reg: dict | None = None) -> dict:
    triage = str(row.get("triage") or rec.get("knowledge_triage") or "observe")
    title = str((rec.get("task") or {}).get("title") or "")
    extra = {}
    if triage == "actionable":
        verdict = "needs_design_review"
        risk = "high"
        reason = ("可落地项涉及代码/主链路改动，当前提案只有方向，没有最小 diff、"
                  "回滚和 A/B 预算；必须先设计评审，不能直接自动落地")
        next_action = "人工/DSH 设计评审：给出最小 diff、回滚、对照实验与验收门槛"
        auto_fix = False
    elif triage == "evaluate":
        reg = eval_reg or {}
        reg_items = reg.get("items") if isinstance(reg.get("items"), dict) else {}
        ev = reg_items.get(str(rec.get("id") or ""))
        ev = ev if isinstance(ev, dict) else {}
        exp_id = str(ev.get("experiment_id") or "")
        exps = reg.get("experiments") if isinstance(reg.get("experiments"), dict) else {}
        exp = exps.get(exp_id) if isinstance(exps.get(exp_id), dict) else {}
        # 只有登记项 + 实验定义 + 成本/质量/失败三条边界齐全，才算有效登记；
        # 否则继续按 needs_controlled_eval 处理，避免“假登记”掩盖未验证项。
        boundaries = ("cost_boundary", "quality_boundary", "failure_boundary")
        registered = bool(exp_id) and all(
            str(exp.get(k) or "").strip() for k in boundaries)
        if registered:
            ev_status = str(ev.get("status") or exp.get("status") or "planned")
            due = str(ev.get("due_at") or exp.get("due_at") or "")
            verdict = "controlled_eval_registered"
            risk = "medium"
            reason = ("评估项已登记离线 A/B（%s，%s）；未完成前不改线上，"
                      "样本不足不得外推" % (exp_id, ev_status))
            if ev_status == "completed":
                next_action = ("登记实验已完成：复核成本/质量/失败边界结论，"
                               "再决定落地或关闭")
            elif ev_status == "rejected":
                next_action = ("登记实验已判定不采用：复核后关闭提案，"
                               "保留失败边界记录")
            else:
                next_action = ("按登记执行离线 A/B（成本/质量/失败边界见 %s）%s；"
                               "完成后复核结论再决定是否落地"
                               % (exp_id, ("，截止 " + due) if due else ""))
            auto_fix = False
            extra = {"eval_experiment_id": exp_id,
                     "eval_status": ev_status,
                     "eval_due_at": due}
        else:
            verdict = "needs_controlled_eval"
            risk = "medium"
            reason = ("评估项需要受控 A/B、样本量或外部数据；当前证据不足，"
                      "直接改代码会把评估结论当成事实")
            if exp_id:
                reason += "（登记项 %s 的实验定义缺少成本/质量/失败边界，暂不视为有效登记）" % exp_id
            next_action = "先设计离线/受控 A/B，记录成本、质量与失败边界，并登记到 docs/controlled_eval_register.json"
            auto_fix = False
    else:
        verdict = "keep_observe"
        risk = "low"
        reason = "观察项，尚无明确可执行改动；保持跟踪，达到触发条件再评估"
        next_action = "持续观察；出现新证据或版本变化时重新 triage"
        auto_fix = False
    review = {
        "verdict": verdict,
        "risk": risk,
        "auto_fix": auto_fix,
        "reason": reason,
        "next_action": next_action,
        "triage": triage,
        "knowledge_url": str(row.get("url") or ""),
        "action": str(row.get("action") or ""),
    }
    review.update(extra)
    return review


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


def _load_eval_register(path: Path) -> dict:
    """读取离线 A/B 登记表；缺失/损坏时安全降级为空登记。"""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        "items": data.get("items") if isinstance(data.get("items"), dict) else {},
        "experiments": (data.get("experiments")
                        if isinstance(data.get("experiments"), dict) else {}),
    }


def _report_fingerprint(lines: list[str]) -> str:
    """报告内容指纹：排除首行运行时间，内容无变化时避免重复落盘。"""
    payload = "\n".join(ln for ln in lines if not ln.startswith("时间："))
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def _next_report_path(report_dir: Path, ts: str) -> Path:
    path = report_dir / ("proposals_self_review_" + ts + ".md")
    if not path.exists():
        return path
    seq = 2
    while True:
        cand = report_dir / ("proposals_self_review_" + ts + "_%d.md" % seq)
        if not cand.exists():
            return cand
        seq += 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=str(DEF_JSON))
    ap.add_argument("--report-dir", default=str(DEF_REPORT))
    ap.add_argument("--eval-register", default=str(EVAL_REGISTER),
                    help="离线 A/B 登记表；已登记 evaluate 项 verdict 改为 "
                         "controlled_eval_registered")
    ap.add_argument("--force-report", action="store_true",
                    help="即使报告内容指纹未变化也写新的时间戳报告")
    ap.add_argument("--include-closed", action="store_true",
                    help="额外只读列示已关闭知识提案并单列（不重审、不写回；"
                         "默认只审 pending/human_confirmation_required）")
    ap.add_argument("--close-observations", action="store_true",
                    help="把 verdict=keep_observe 的 knowledge 观察项标记 closed"
                         "（知识条目保留，triage 变化会生成新提案）")
    a = ap.parse_args(argv)
    eval_reg = _load_eval_register(Path(a.eval_register))
    know = _knowledge_rows()
    active_statuses = ("pending", "human_confirmation_required")
    props = []
    closed_props = []
    closed_now = 0
    # 全量状态分布：closed/expired 等历史项只计数、不重审、不写回，避免报告
    # 把「历史已关闭观察项」误写成「全部 pending」。
    all_status: Counter = Counter()
    closed_obs_total = 0
    for p in sorted(PDIR.glob("*.json")):
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        _st = str(rec.get("status") or "")
        _origin0 = str(rec.get("origin") or "")
        _is_active = _st in active_statuses
        _is_closed_kn = (_st == "closed"
                         and _origin0 == "agent_daemon_knowledge")
        if not p.name.startswith("_"):
            all_status[_st or "unknown"] += 1
            if _is_closed_kn:
                closed_obs_total += 1
        # 默认只审 pending；closed 知识提案历史量大且会被反复写回，
        # 仅在显式 --include-closed 时单列复核，不混入 pending 统计。
        if not _is_active and not (a.include_closed and _is_closed_kn):
            continue
        if not _is_active:
            # --include-closed：只读列示已关闭知识提案，复用最近一次结论，
            # 不重审、不写回，避免历史关闭文件被每轮改写。
            last = rec.get("self_review")
            last = last if isinstance(last, dict) else {}
            closed_props.append({"id": rec.get("id"),
                                 "title": (rec.get("task") or {}).get("title") or "",
                                 "origin": _origin0, "status": _st,
                                 **last})
            continue
        origin = _origin0
        row = know.get(str(rec.get("knowledge_key") or ""))
        if origin == "agent_daemon_knowledge" and row:
            review = _review_knowledge(rec, row, eval_reg)
        elif origin == "agent_daemon_knowledge":
            review = {"verdict": "knowledge_missing", "risk": "low",
                      "auto_fix": False, "reason": "知识条目已移除，提案应关闭",
                      "next_action": "标记 superseded", "triage": ""}
        else:
            review = _review_general(rec)
        review["reviewed_at"] = time.time()
        review["source"] = origin or "general"
        item = {"id": rec.get("id"),
                "title": (rec.get("task") or {}).get("title") or "",
                "origin": origin, "status": _st,
                **review}
        hist = list(rec.get("self_reviews") or [])
        hist.append(dict(review))
        rec["self_reviews"] = hist[-8:]
        rec["self_review"] = review
        rec["reviewed_at"] = review["reviewed_at"]
        # ★ 观察项收口：knowledge observe 没有可执行动作，长期挂在 pending 会让
        #   「待人工确认」失真（审的是观察项，不是决策项）。仅显式传
        #   --close-observations 时收口，知识库条目原样保留，可复评。
        if (a.close_observations
                and origin == "agent_daemon_knowledge"
                and str(review.get("verdict") or "") == "keep_observe"):
            rec["status"] = "closed"
            rec["closed_at"] = time.time()
            rec["closed_reason"] = ("keep_observe：观察项，无可执行动作；"
                                    "知识条目保留，triage 变化会重新提案")
            _st = "closed"
            item["status"] = _st
            closed_now += 1
        _atomic_json(p, rec)
        props.append(item)
    counts = Counter(x.get("verdict") for x in props)
    risks = Counter(x.get("risk") for x in props)
    auto = [x for x in props if x.get("auto_fix")]
    high = [x for x in props if x.get("risk") in ("high", "medium")]
    _human_statuses = {"pending", "human_confirmation_required"}
    _active = [x for x in props
               if str(x.get("status") or "") in _human_statuses]
    _closed_obs = closed_now
    # ★ 口径修正：human_confirmation_required / need_human 原来直接等于 pending
    #   数量，把「知识观察项」也算成人工确认项，读数虚高且误导巡检。现在只统计
    #   真正需要人工决策的 verdict；观察项走 --close-observations 收口。
    _human_gate = {"human_review", "human_p0", "needs_design_review"}
    _need_human = [x for x in props
                   if str(x.get("verdict") or "") in _human_gate]
    _eval_registered = [x for x in props
                        if str(x.get("verdict") or "") ==
                        "controlled_eval_registered"]
    summary = {
        "ok": True, "ts": time.time(),
        "pending": len(_active),
        "pending_observations": sum(
            1 for x in _active
            if str(x.get("origin") or "") == "agent_daemon_knowledge"),
        "total": sum(all_status.values()),
        "status_counts": dict(all_status),
        "closed": all_status.get("closed", 0),
        "expired": all_status.get("expired", 0),
        "reviewed_total": len(props),
        "include_closed": bool(a.include_closed),
        "closed_reviewed": len(closed_props),
        "closed_items": closed_props,
        "closed_observations": closed_obs_total,
        "closed_now": _closed_obs,
        "human_confirmation_required": len(_need_human),
        "statuses": dict(Counter(x.get("status") for x in props)),
        "verdicts": dict(counts), "risks": dict(risks),
        "auto_fix_candidates": len(auto),
        "need_human": len(_need_human),
        "controlled_eval_registered": len(_eval_registered),
        "items": props,
    }
    out = Path(a.json_out)
    scope = ("pending/human_confirmation_required 提案（closed/expired 只计数，不重审）"
             if not a.include_closed
             else "pending/human_confirmation_required 提案 + 已关闭知识提案只读单列（--include-closed）")
    lines = [
        "# DSH 提案逐条自审与复评报告",
        "",
        "时间：%s" % time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "范围：%s" % scope,
        "",
        "## 汇总",
        "",
        "- 提案全量：%d（pending %d / closed %d / expired %d / 其他 %d）"
        % (sum(all_status.values()), all_status.get("pending", 0),
           all_status.get("closed", 0), all_status.get("expired", 0),
           sum(all_status.values()) - all_status.get("pending", 0)
           - all_status.get("closed", 0) - all_status.get("expired", 0)),
        "- 审查对象：%d（%s）" % (len(props), json.dumps(dict(Counter(x.get("status") for x in props)), ensure_ascii=False)),
        "- 历史已关闭知识观察项：%d（只统计、不重审；本轮新收口 %d）"
        % (closed_obs_total, closed_now),
        *(["- 已关闭知识提案单列：%d（不参与 pending 统计）" % len(closed_props)]
          if a.include_closed else []),
        "- 自动修复候选：%d" % len(auto),
        "- 需人工确认：%d" % summary["need_human"],
        "- 已登记离线 A/B：%d" % len(_eval_registered),
        "- verdict：%s" % json.dumps(dict(counts), ensure_ascii=False),
        "- risk：%s" % json.dumps(dict(risks), ensure_ascii=False),
        "",
        "## 高风险 / 需关注清单（含需人工确认与已登记离线 A/B）",
        "",
        "| ID | 风险 | 结论 | 标题 | 原因 / 下一步 |",
        "|---|---|---|---|---|",
    ]
    for x in high:
        lines.append("| %s | %s | %s | %s | %s / %s |" % (
            x.get("id"), x.get("risk"), x.get("verdict"),
            _short(x.get("title"), 80), _short(x.get("reason"), 120),
            _short(x.get("next_action"), 100)))
    lines += ["", "## 全部复评逐条结果", "",
              "| ID | 状态 | 来源 | triage | 风险 | 结论 | 自动修复 | 标题 |",
              "|---|---|---|---|---|---|---|---|"]
    for x in props:
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            x.get("id"), x.get("status"), x.get("source"), x.get("triage") or "-",
            x.get("risk"), x.get("verdict"),
            "是" if x.get("auto_fix") else "否",
            _short(x.get("title"), 100)))
    if a.include_closed:
        lines += ["", "## 已关闭知识提案单列（--include-closed，不代表待处理）", "",
                  "| ID | 状态 | 来源 | triage | 风险 | 结论 | 标题 |",
                  "|---|---|---|---|---|---|---|"]
        for x in closed_props:
            lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (
                x.get("id"), x.get("status"), x.get("source"),
                x.get("triage") or "-", x.get("risk"), x.get("verdict"),
                _short(x.get("title"), 100)))
    lines += ["", "## 分析口径", "",
              "- 默认只审 pending/human_confirmation_required；已关闭知识提案仅在 --include-closed 时只读单列，不重审、不写回，也不参与 pending 统计。",
              "- `status_counts`/`total` 为全量扫描口径：closed、expired 等历史状态只计数，不代表待办；`pending` 才是本轮审查对象数。",
              "- knowledge actionable：需要设计评审、最小 diff、回滚和实验预算，不能直接落地。",
              "- knowledge evaluate：未登记 -> needs_controlled_eval；已登记且成本/质量/失败边界齐全 -> controlled_eval_registered，按登记表执行离线 A/B。",
              "- knowledge observe：保持观察，达到触发条件再评估。",
              "- 非 knowledge：按 P0/类别/方案完整性判断是否进入自动修复候选。",
              "- 本脚本不直接改源码；自动修复仍由守卫 Autopilot 工作流执行。",
              ""]
    fp = _report_fingerprint(lines)
    prev = {}
    try:
        prev = json.loads(out.read_text(encoding="utf-8"))
    except Exception:
        prev = {}
    prev_fp = str(prev.get("report_fingerprint") or "")
    prev_report = str(prev.get("report") or "")
    report_dir = Path(a.report_dir).resolve()
    prev_path = Path(prev_report) if prev_report else None
    # 指纹相同且上一份报告仍在本目录时才跳过；报告被清理/目录变更时重建，
    # 避免「latest 指向不存在的报告、巡检读空」。
    prev_report_exists = bool(
        prev_path and prev_path.is_file()
        and prev_path.resolve().parent == report_dir)
    report_written = False
    if a.force_report or fp != prev_fp or not prev_report_exists:
        ts = time.strftime("%Y%m%d_%H%M")
        report = _next_report_path(Path(a.report_dir), ts)
        report.parent.mkdir(parents=True, exist_ok=True)
        report.write_text(chr(10).join(lines), encoding="utf-8")
        report_written = True
    else:
        # 内容指纹未变化：只刷新 latest.json，不再新增时间戳报告。
        report = prev_path
    summary["report"] = str(report) if report else ""
    summary["report_written"] = report_written
    summary["report_fingerprint"] = fp
    _atomic_json(out, summary)
    print(json.dumps({"ok": True, "pending": summary["pending"],
                      "pending_observations": summary["pending_observations"],
                      "human_confirmation_required":
                          summary["human_confirmation_required"],
                      "total": summary["total"],
                      "status_counts": summary["status_counts"],
                      "closed": summary["closed"],
                      "expired": summary["expired"],
                      "reviewed_total": summary["reviewed_total"],
                      "include_closed": summary["include_closed"],
                      "closed_reviewed": summary["closed_reviewed"],
                      "closed_observations": summary["closed_observations"],
                      "closed_now": summary["closed_now"],
                      "auto_fix_candidates": len(auto),
                      "need_human": summary["need_human"],
                      "controlled_eval_registered":
                          summary["controlled_eval_registered"],
                      "verdicts": dict(counts), "risks": dict(risks),
                      "json_out": str(out),
                      "report": summary["report"],
                      "report_written": report_written},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
