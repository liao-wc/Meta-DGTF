# -*- coding: utf-8 -*-
"""战略目标校准：把完成结果/成本/收益回灌成提案权重。

★ 与 oracle_calibration.SourceCalibrator 同思路（从反馈学习权重），但作用于
战略层：propose 会提案，但 priority/risk/收益可能偏差；本模块用真实的
GoalStore 完成记录（done/failed + elapsed_s + cost）统计每个"主题特征"的
历史成功率与成本，产出校准读数，供 propose 写进 prompt 与 priority 建议。

设计红线：
- 只读 GoalStore 的终态记录，不改目标、不伪造完成。
- 读数落 strategic_calibration.json 快照，可审计（哪些样本、什么权重）。
- 校准是建议不是命令：propose 仍由模型决策，但 prompt 会带"主题 X 历史
  成功率 Y%、平均耗时 Z"——**判据要证明这真的影响 prompt**，不是摆设。
- 样本太少（< MIN_SAMPLES）的类别不产权重，避免小样本过拟合。
"""
from __future__ import annotations

import json
import math
import re
import time
from pathlib import Path

MIN_SAMPLES = 2
# 主题特征：从标题/说明里抽稳定关键词，作为回灌分组的桶。
TOPIC_WORDS = (
    "验收", "修复", "性能", "文档", "部署", "测试", "记忆", "预算",
    "评审", "依赖", "界面", "浏览器", "安全", "回滚", "战略", "本地模型",
)
RISK_ORDER = {"low": 1, "medium": 2, "high": 3}


def _topics(text: str) -> list:
    t = str(text or "")
    found = [w for w in TOPIC_WORDS if w in t]
    return found[:3] or ["其他"]


def _cost_of(goal: dict) -> float:
    result = goal.get("result") or {}
    for k in ("elapsed_s", "cost", "tokens"):
        v = result.get(k)
        if isinstance(v, (int, float)) and v > 0:
            return float(v)
    return 0.0


def observe(goals: list) -> dict:
    """从终态目标统计每个主题的 done/failed 与成本。纯函数。"""
    buckets = {}
    for g in goals or []:
        status = str(g.get("status") or "")
        if status not in ("done", "failed"):
            continue
        topics = _topics(str(g.get("title") or "") + " "
                         + str(g.get("objective") or ""))
        cost = _cost_of(g)
        for topic in topics:
            b = buckets.setdefault(topic, {"done": 0, "failed": 0,
                                           "cost_sum": 0.0, "samples": 0})
            b["samples"] += 1
            b["cost_sum"] += cost
            if status == "done":
                b["done"] += 1
            else:
                b["failed"] += 1
    return buckets


def weights(buckets: dict) -> dict:
    """把统计转成校准权重：成功率低→priority 建议下调、risk 建议上调。"""
    out = {}
    for topic, b in buckets.items():
        n = int(b.get("samples") or 0)
        if n < MIN_SAMPLES:
            continue
        rate = float(b["done"]) / n
        avg = float(b["cost_sum"]) / n
        # 成功率低 → priority 建议低（少承诺）；失败多 → risk 建议高（要谨慎）
        pri_adj = -1 if rate < 0.5 else (1 if rate >= 0.9 else 0)
        risk_up = rate < 0.5
        out[topic] = {"samples": n, "success_rate": round(rate, 3),
                      "avg_cost": round(avg, 2),
                      "priority_adj": pri_adj, "risk_up": risk_up,
                      "confidence": round(1 - math.exp(-n), 3)}
    return out


def _snapshot_path(root: Path) -> Path:
    return root / "dgtf_memory" / "autonomy" / "strategic_calibration.json"


def calibrate(root=".", goals: list = None) -> dict:
    """从 GoalStore 读终态目标 → 观察 → 权重 → 落快照。"""
    root = Path(root).resolve()
    if goals is None:
        from .goal_store import GoalStore
        goals = GoalStore(root).goals()
    buckets = observe(goals)
    w = weights(buckets)
    snap = {"schema": "meta_dgtf.autonomy.strategy_calibration.v1",
            "ts": time.time(), "buckets": buckets, "weights": w,
            "min_samples": MIN_SAMPLES}
    p = _snapshot_path(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(snap, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        tmp.replace(p)
    except Exception:
        pass
    return snap


def prompt_hint(snap: dict) -> str:
    """把校准读数变成写进 propose prompt 的一段话（可观测、可判据）。"""
    w = (snap or {}).get("weights") or {}
    if not w:
        return ""
    lines = ["[历史校准] 以下主题的历史成功率/成本已回灌，请据此调整优先级与风险："]
    for topic, v in sorted(w.items(), key=lambda kv: kv[1]["success_rate"]):
        lines.append("  - %s：成功率 %.0f%%（%d 样本），平均成本 %.1f；"
                     "建议 priority 调整 %+d，%s"
                     % (topic, v["success_rate"] * 100, v["samples"],
                        v["avg_cost"], v["priority_adj"],
                        "提高风险等级" if v["risk_up"] else "风险等级不变"))
    return "\n".join(lines)


def adjusted_priority(proposal: dict, snap: dict) -> int:
    """按提案主题的主题权重给 priority 建议（纯函数，供 _normalize 采用）。"""
    try:
        base = max(1, min(5, int(proposal.get("priority") or 3)))
    except Exception:
        base = 3
    w = (snap or {}).get("weights") or {}
    text = str(proposal.get("title") or "") + " " + str(proposal.get("objective") or "")
    adjs = [w[t].get("priority_adj", 0) for t in _topics(text) if t in w]
    if not adjs:
        return base
    # 取最保守（最低）的调整，避免高估收益。
    return max(1, min(5, base + min(adjs)))
