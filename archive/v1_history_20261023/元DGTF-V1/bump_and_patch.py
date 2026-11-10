#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bump_and_patch.py — 生成元DGTF的下一版，不覆盖源文件。

用法：
  python bump_and_patch.py 元DGTF-V1.21.18.py

行为：
  1. 读源文件（只读）
  2. 从 __version__ 检测旧版本 → patch+1 得到新版本
  3. 更新 __version__ 和头部 docstring
  4. 应用 9 条研究层优化（23 个补丁块）
  5. 输出到新文件（文件名里版本号自动替换）
  6. py_compile 校验；失败则删除新文件并报错
  7. 源文件不动

对应 9 条建议：
  P0-1 跨圈合并用实际圈数
  P0-2 停止理由聚合显示
  P0-3 债务终局清算日志透明化
  P1-1 refinement 概念
  P1-2 不可判定结构覆盖率
  P2-1 converged 复核（needs_recheck）
  P2-2 is_stalled() 纳入停止
  P3-1 覆盖率按深度加权
  P3-2 已含在 P1-1
"""

import re
import sys
import py_compile
from pathlib import Path


# ============================================================
# 工具
# ============================================================
def bump_patch(ver: str) -> str:
    """'1.21.18' → '1.21.19'"""
    parts = ver.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"不认识的版本号格式: {ver!r}（期望 X.Y.Z）")
    parts[2] = str(int(parts[2]) + 1)
    return ".".join(parts)


def new_filename(src: Path, old_ver: str, new_ver: str) -> Path:
    """把文件名里的旧版本号替换为新版本号；没有则加后缀。"""
    stem = src.stem  # 元DGTF-V1.21.18
    if old_ver in stem:
        new_stem = stem.replace(old_ver, new_ver)
    else:
        new_stem = f"{stem}_v{new_ver}"
    return src.parent / f"{new_stem}{src.suffix}"


# ============================================================
# 补丁块（按顺序应用）
# ============================================================
PATCHES = []


# ---------- P0-1：跨圈合并用实际圈数 ----------
PATCHES.append((
    "P0-1 跨圈合并用实际圈数",
    r'''                self.vp(f"   🧺 跨圈合并：候选 {len(all_candidates)} 条 / "
                        f"& {len(all_amps)} 条 / 线头 {len(all_threads)} 条"
                        f"（去重后，覆盖 {rounds_n} 圈）")''',
    r'''                actual_rounds = view.rounds_run or rounds_n
                self.vp(f"   🧺 跨圈合并：候选 {len(all_candidates)} 条 / "
                        f"& {len(all_amps)} 条 / 线头 {len(all_threads)} 条"
                        f"（去重后，覆盖 {actual_rounds} 圈）")''',
))


# ---------- P0-2 + P2-2：停止理由聚合 + is_stalled ----------
PATCHES.append((
    "P0-2/P2-2 停止理由聚合 + is_stalled 补充",
    r'''                # 停止判断
                stop = ""
                if rounds_n > 1 and r_idle_limit > 0:
                    if idle_new_amp >= r_idle_limit:
                        stop = (f"连续 {idle_new_amp} 轮无新 &（沉淀完了），"
                                f"螺旋停止")
                    elif idle_new_thread >= r_idle_limit:
                        stop = (f"连续 {idle_new_thread} 轮无线头新增"
                                f"（方向走完了），螺旋停止")
                if not stop and rounds_n > 1 and r_stall_limit > 0 \
                        and idle_stall >= r_stall_limit:
                    stop = (f"连续 {idle_stall} 轮有新增但无推进"
                            f"（{stall_why}），螺旋停止")
                # v1.21 [P0-3] 研究层双通道收敛（层内补充停止）
                if (not stop and entry == "1"
                        and self.dec_tracker is not None
                        and self.und_tracker is not None
                        and self.dec_tracker.converged
                        and self.und_tracker.converged):
                    stop = "研究层双通道均收敛，螺旋停止"
                if not stop and rounds_n > 1 and layer_no >= soft_max:
                    product = view.manifest or ""
                    if prev_product and product and _similar(
                            prev_product, product, sim_thr):
                        stop = "产物相似度高，自然安住"
                    else:
                        if entry == "both":
                            stable = [s for s in self.pools[entry].duel_suspensions
                                      if s.get("status") == "stable"]
                        else:
                            stable = [s for s in self.pools[entry].suspensions
                                      if s.get("status") == "stable"]
                        if len(stable) >= stable_need:
                            stop = "悬置决定稳定，自然安住"
                    if not stop and view.idle:
                        idles += 1
                        if idles >= idle_limit:
                            stop = ("无新张力（材料耗尽），螺旋停止"
                                    if entry == "both"
                                    else "无新元决策（元决策耗尽），螺旋停止"
                                    if entry == "all"
                                    else "连续空转，螺旋停止")
                    elif not view.idle:
                        idles = 0''',
    r'''                # v1.21.19 [P0-2] 停止判断：聚合所有命中理由
                stop_reasons: List[str] = []

                if rounds_n > 1 and r_idle_limit > 0:
                    if idle_new_amp >= r_idle_limit:
                        stop_reasons.append(
                            f"连续 {idle_new_amp} 轮无新 &（沉淀完了）")
                    if idle_new_thread >= r_idle_limit:
                        stop_reasons.append(
                            f"连续 {idle_new_thread} 轮无线头新增（方向走完了）")

                if (rounds_n > 1 and r_stall_limit > 0
                        and idle_stall >= r_stall_limit):
                    stop_reasons.append(
                        f"连续 {idle_stall} 轮有新增但无推进（{stall_why}）")

                if (entry == "1"
                        and self.dec_tracker is not None
                        and self.und_tracker is not None
                        and self.dec_tracker.converged
                        and self.und_tracker.converged):
                    stop_reasons.append("研究层双通道均收敛")

                # v1.21.19 [P2-2] 双通道未收敛但均已停滞
                if (entry == "1"
                        and self.dec_tracker is not None
                        and self.und_tracker is not None
                        and not (self.dec_tracker.converged
                                 and self.und_tracker.converged)
                        and self.dec_tracker.is_stalled()
                        and self.und_tracker.is_stalled()):
                    stop_reasons.append("双通道均停滞（qdist 无改善）")

                if rounds_n > 1 and layer_no >= soft_max:
                    product = view.manifest or ""
                    if (prev_product and product
                            and _similar(prev_product, product, sim_thr)):
                        stop_reasons.append("产物相似度高，自然安住")
                    else:
                        if entry == "both":
                            stable = [s for s in self.pools[entry].duel_suspensions
                                      if s.get("status") == "stable"]
                        else:
                            stable = [s for s in self.pools[entry].suspensions
                                      if s.get("status") == "stable"]
                        if len(stable) >= stable_need:
                            stop_reasons.append("悬置决定稳定，自然安住")
                    if not stop_reasons and view.idle:
                        idles += 1
                        if idles >= idle_limit:
                            if entry == "both":
                                stop_reasons.append("无新张力（材料耗尽）")
                            elif entry == "all":
                                stop_reasons.append("无新元决策（元决策耗尽）")
                            else:
                                stop_reasons.append("连续空转")
                    elif not view.idle:
                        idles = 0

                stop = ""
                if stop_reasons:
                    stop = " + ".join(stop_reasons) + "，螺旋停止"''',
))


# ---------- P0-3：债务终局清算日志透明化 ----------
PATCHES.append((
    "P0-3 债务终局清算日志透明化",
    r'''            if (entry == "1"
                    and self.pools["1"].deferrals
                    and _action_on(self.config, "settle_research")):
                stl = self._settle_research(max(1, rounds_n))
                if not stl["clean"] and view is not None:
                    view.closure_reason = (
                        f"soft_max_unsettled（{stl['leftover']} 项债务未清算）")
                    self.vp(f"   ⚠️ 终局清算：{stl['leftover']} 项未清算"
                            f"（不是停止理由，单列）")''',
    r'''            if (entry == "1"
                    and self.pools["1"].deferrals
                    and _action_on(self.config, "settle_research")):
                deferred_count = sum(
                    1 for d in self.pools["1"].deferrals
                    if d["status"] == "deferred")
                if deferred_count > 0:
                    self.vp(f"   📋 研究螺旋停止时仍有 {deferred_count} 笔"
                            f"延迟债务，进入终局清算")
                stl = self._settle_research(max(1, rounds_n))
                if stl["clean"]:
                    self.vp("   ✓ 终局清算完成：全部债务已交代"
                            "（handled / escalated / dropped）")
                elif view is not None:
                    view.closure_reason = (
                        f"soft_max_unsettled（{stl['leftover']} 项债务未清算）")
                    self.vp(f"   ⚠️ 终局清算：{stl['leftover']} 项未清算"
                            f"（不是停止理由，单列）")''',
))


# ---------- P1-1：View.refinements 字段 ----------
PATCHES.append((
    "P1-1 View.refinements 字段",
    r'''    untouched: List[dict] = field(default_factory=list)
    suspensions: List[dict] = field(default_factory=list)
    engagements: List[dict] = field(default_factory=list)
    reconfirmations: List[dict] = field(default_factory=list)''',
    r'''    untouched: List[dict] = field(default_factory=list)
    suspensions: List[dict] = field(default_factory=list)
    engagements: List[dict] = field(default_factory=list)
    # v1.21.19 [P1-1] refinement：对已 answered 子问题的再次推进
    refinements: List[dict] = field(default_factory=list)
    reconfirmations: List[dict] = field(default_factory=list)''',
))


# ---------- P1-1：Pool.refinements 字段 ----------
PATCHES.append((
    "P1-1 Pool.refinements 字段",
    r'''    duel_alignment: dict = field(default_factory=dict)
    engagements: List[dict] = field(default_factory=list)
    # v1.21 [P0-2] 研究层双通道累积''',
    r'''    duel_alignment: dict = field(default_factory=dict)
    engagements: List[dict] = field(default_factory=list)
    # v1.21.19 [P1-1] refinement：对已 answered 子问题的再次推进
    refinements: List[dict] = field(default_factory=list)
    # v1.21 [P0-2] 研究层双通道累积''',
))


# ---------- P1-1：Pool.to_dict ----------
PATCHES.append((
    "P1-1 Pool.to_dict 加 refinements",
    r'''                "duel_alignment": self.duel_alignment,
                "engagements": self.engagements,
                "decidable_channel": self.decidable_channel,
                "undecidable_channel": self.undecidable_channel}''',
    r'''                "duel_alignment": self.duel_alignment,
                "engagements": self.engagements,
                # v1.21.19 [P1-1]
                "refinements": self.refinements,
                "decidable_channel": self.decidable_channel,
                "undecidable_channel": self.undecidable_channel}''',
))


# ---------- P1-1 + P3-1：update_deferrals ----------
PATCHES.append((
    "P1-1/P3-1 update_deferrals refinement + depth",
    r'''def update_deferrals(pool, view, layer: int, cfg: dict) -> dict:
    stats = {"new": 0, "confirmed": 0, "handled": 0,
             "escalated": 0, "answered": 0, "invalid": 0}
    sub_by_id = {s.get("id"): s for s in pool.sub_questions}

    for e in (view.escalations or []):
        sid = e.get("sub_id")
        sq = sub_by_id.get(sid)
        if sq is None or sq.get("decidability") == "undecidable":
            continue
        frm = sq.get("decidability", "decidable")
        sq["decidability"] = "undecidable"
        pool.escalations.append({
            "sub_id": sid, "question": sq.get("question", ""),
            "from": frm, "to": "undecidable", "layer": layer,
            "reason": str(e.get("reason", ""))[:200],
            "note": "立刻挪、单向不可逆（蓝图 §二）",
        })
        stats["escalated"] += 1
        for d in pool.deferrals:
            if d.get("sub_id") == sid and d.get("status") == "deferred":
                d["status"] = "escalated"
                d["resolved_at"] = layer
                d["resolution_reason"] = "因分类变更（escalation）"

    for d in (view.deferrals or []):
        sid = d.get("sub_id")
        sq = sub_by_id.get(sid)
        if sq is None:
            continue
        cond = str(d.get("revisit_condition", "")).strip()
        if not _valid_revisit(cond):
            stats["invalid"] += 1
            continue
        reason = str(d.get("reason", "")).strip()
        if len(reason) < 4:
            stats["invalid"] += 1
            continue
        if any(x.get("sub_id") == sid and x.get("status") == "deferred"
               for x in pool.deferrals):
            continue
        pool.deferrals.append({
            "id": f"d_{len(pool.deferrals) + 1:03d}",
            "sub_id": sid,
            "sub_question": sq.get("question", "")[:200],
            "reason": str(d.get("reason", ""))[:200],
            "revisit_condition": cond[:120],
            "layer": layer,
            "last_reconfirmed_layer": layer,
            "status": "deferred",
            "resolved_at": None,
            "resolution_reason": "",
        })
        stats["new"] += 1

    ok = {str(r.get("deferral_id", "")) for r in (view.reconfirmations or [])}
    for x in pool.deferrals:
        if x["status"] == "deferred" and x["id"] in ok:
            x["last_reconfirmed_layer"] = layer
            stats["confirmed"] += 1

    done = {str(r.get("deferral_id", "")): str(r.get("how", "")).strip()
            for r in (view.resolutions or [])}
    for x in pool.deferrals:
        if x["status"] == "deferred" and x["id"] in done:
            x["status"] = "handled"
            x["resolved_at"] = layer
            x["resolution_reason"] = done[x["id"]] or "已清偿"
            stats["handled"] += 1

    for e in (view.engagements or []):
        sid = e.get("sub_id")
        sq = sub_by_id.get(sid)
        if sq is not None and sq.get("status") != "answered":
            sq["status"] = "answered"
            stats["answered"] += 1
        for x in pool.deferrals:
            if x.get("sub_id") == sid and x["status"] == "deferred":
                x["status"] = "handled"
                x["resolved_at"] = layer
                x["resolution_reason"] = "对应子问题被直接回答"
                stats["handled"] += 1

    return stats''',
    r'''def update_deferrals(pool, view, layer: int, cfg: dict) -> dict:
    """v1.21.19 [P1-1] 新增 refined 统计。

    对已 answered 子问题的再次推进，记入 pool.refinements，
    不计入覆盖率，但保留痕迹。

    v1.21.19 [P3-1] engagement 可带 depth，用于覆盖率按深度加权。
    """
    stats = {"new": 0, "confirmed": 0, "handled": 0,
             "escalated": 0, "answered": 0, "invalid": 0,
             "refined": 0}
    sub_by_id = {s.get("id"): s for s in pool.sub_questions}

    for e in (view.escalations or []):
        sid = e.get("sub_id")
        sq = sub_by_id.get(sid)
        if sq is None or sq.get("decidability") == "undecidable":
            continue
        frm = sq.get("decidability", "decidable")
        sq["decidability"] = "undecidable"
        pool.escalations.append({
            "sub_id": sid, "question": sq.get("question", ""),
            "from": frm, "to": "undecidable", "layer": layer,
            "reason": str(e.get("reason", ""))[:200],
            "note": "立刻挪、单向不可逆（蓝图 §二）",
        })
        stats["escalated"] += 1
        for d in pool.deferrals:
            if d.get("sub_id") == sid and d.get("status") == "deferred":
                d["status"] = "escalated"
                d["resolved_at"] = layer
                d["resolution_reason"] = "因分类变更（escalation）"

    for d in (view.deferrals or []):
        sid = d.get("sub_id")
        sq = sub_by_id.get(sid)
        if sq is None:
            continue
        cond = str(d.get("revisit_condition", "")).strip()
        if not _valid_revisit(cond):
            stats["invalid"] += 1
            continue
        reason = str(d.get("reason", "")).strip()
        if len(reason) < 4:
            stats["invalid"] += 1
            continue
        if any(x.get("sub_id") == sid and x.get("status") == "deferred"
               for x in pool.deferrals):
            continue
        pool.deferrals.append({
            "id": f"d_{len(pool.deferrals) + 1:03d}",
            "sub_id": sid,
            "sub_question": sq.get("question", "")[:200],
            "reason": str(d.get("reason", ""))[:200],
            "revisit_condition": cond[:120],
            "layer": layer,
            "last_reconfirmed_layer": layer,
            "status": "deferred",
            "resolved_at": None,
            "resolution_reason": "",
        })
        stats["new"] += 1

    ok = {str(r.get("deferral_id", "")) for r in (view.reconfirmations or [])}
    for x in pool.deferrals:
        if x["status"] == "deferred" and x["id"] in ok:
            x["last_reconfirmed_layer"] = layer
            stats["confirmed"] += 1

    done = {str(r.get("deferral_id", "")): str(r.get("how", "")).strip()
            for r in (view.resolutions or [])}
    for x in pool.deferrals:
        if x["status"] == "deferred" and x["id"] in done:
            x["status"] = "handled"
            x["resolved_at"] = layer
            x["resolution_reason"] = done[x["id"]] or "已清偿"
            stats["handled"] += 1

    for e in (view.engagements or []):
        sid = e.get("sub_id")
        sq = sub_by_id.get(sid)
        if sq is None:
            continue
        if sq.get("status") != "answered":
            # 首次回答
            sq["status"] = "answered"
            sq["answered_at_layer"] = layer
            # v1.21.19 [P3-1] 从 engagement 读 depth；缺省 1.0
            try:
                depth = float(e.get("depth", 1.0))
            except (TypeError, ValueError):
                depth = 1.0
            sq["depth"] = max(0.0, min(1.0, depth))
            stats["answered"] += 1
        else:
            # v1.21.19 [P1-1] refinement：对已 answered 子问题的再次推进
            how = str(e.get("how", "")).strip()[:160]
            if how:
                dup = any(
                    r.get("sub_id") == sid
                    and _similar(r.get("how", ""), how, 0.85)
                    for r in pool.refinements)
                if not dup:
                    pool.refinements.append({
                        "sub_id": sid,
                        "sub_question": sq.get("question", "")[:200],
                        "how": how,
                        "layer": layer,
                    })
                    stats["refined"] += 1
                    # v1.21.19 [P3-1] refinement 可提升 depth（增量上限 1.0）
                    try:
                        rd = float(e.get("depth", 0.0))
                    except (TypeError, ValueError):
                        rd = 0.0
                    if rd > 0:
                        cur = float(sq.get("depth", 1.0))
                        sq["depth"] = max(0.0, min(1.0, cur + rd))
        for x in pool.deferrals:
            if x.get("sub_id") == sid and x["status"] == "deferred":
                x["status"] = "handled"
                x["resolved_at"] = layer
                x["resolution_reason"] = "对应子问题被直接回答"
                stats["handled"] += 1

    return stats''',
))


# ---------- P3-1：coverage_of ----------
PATCHES.append((
    "P3-1 coverage_of 按 depth 加权",
    r'''def coverage_of(pool, cfg: dict) -> Optional[float]:
    """可判定覆盖率。

    无 decidable 子问题时返回 None——通道不存在，而不是 100%。
    这区分“已经做完”与“没有可做的”。
    """
    subs = [s for s in pool.sub_questions
            if s.get("decidability") == "decidable"]
    if not subs:
        return None
    tot = sum(float(s.get("weight", 1.0)) for s in subs)
    if tot <= 0:
        return None
    cov = 0.0
    deferred_ids = {d.get("sub_id") for d in pool.deferrals
                    if d.get("status") == "deferred"}
    for s in subs:
        w = float(s.get("weight", 1.0))
        if s.get("status") == "answered":
            cov += w
        elif s.get("id") in deferred_ids:
            cov += w * 0.2
    return cov / tot''',
    r'''def coverage_of(pool, cfg: dict) -> Optional[float]:
    """可判定覆盖率。

    无 decidable 子问题时返回 None——通道不存在，而不是 100%。
    这区分“已经做完”与“没有可做的”。

    v1.21.19 [P3-1] 按 depth 加权：
      answered 子问题的贡献 = weight × depth（depth 0-1，默认 1.0）
      deferred 子问题的贡献 = weight × 0.2
      depth 默认 1.0，LLM 不填时行为与旧版完全一致。
    """
    subs = [s for s in pool.sub_questions
            if s.get("decidability") == "decidable"]
    if not subs:
        return None
    tot = sum(float(s.get("weight", 1.0)) for s in subs)
    if tot <= 0:
        return None
    cov = 0.0
    deferred_ids = {d.get("sub_id") for d in pool.deferrals
                    if d.get("status") == "deferred"}
    for s in subs:
        w = float(s.get("weight", 1.0))
        if s.get("status") == "answered":
            # v1.21.19 [P3-1] 按 depth 加权
            try:
                depth = float(s.get("depth", 1.0))
            except (TypeError, ValueError):
                depth = 1.0
            depth = max(0.0, min(1.0, depth))
            cov += w * depth
        elif s.get("id") in deferred_ids:
            cov += w * 0.2
    return cov / tot''',
))


# ---------- P2-1：ChannelTracker.__init__ ----------
PATCHES.append((
    "P2-1 ChannelTracker.__init__ 加 needs_recheck",
    r'''        self.qdist_history: List[float] = []
        self.coverage_history: List[float] = []
        self.structural_history: List[List[str]] = []
        self.und_clarity_history: List[float] = []

    def update_decidable(self, coverage_ratio: float,''',
    r'''        self.qdist_history: List[float] = []
        self.coverage_history: List[float] = []
        self.structural_history: List[List[str]] = []
        self.und_clarity_history: List[float] = []
        # v1.21.19 [P2-1] 已收敛但停滞的复核标志
        self.needs_recheck: bool = False

    def update_decidable(self, coverage_ratio: float,''',
))


# ---------- P1-2 + P2-1：ChannelTracker.update_undecidable ----------
PATCHES.append((
    "P1-2/P2-1 ChannelTracker.update_undecidable",
    r'''    def update_undecidable(self, structural_amps: List[str],
                           clarity: float) -> dict:
        qdist = max(0.0, min(1.0, 1.0 - clarity))
        improvement = self.last_qdist - qdist
        if improvement < self.min_improvement and len(self.qdist_history) >= 1:
            self.stall_streak += 1
        else:
            self.stall_streak = 0
        self.last_qdist = qdist
        self.qdist_history.append(qdist)
        self.structural_history.append(list(structural_amps))
        self.und_clarity_history.append(clarity)
        return {"qdist": qdist, "improvement": improvement,
                "stall_streak": self.stall_streak}''',
    r'''    def update_undecidable(self, structural_amps: List[str],
                           clarity: float,
                           structural_coverage: Optional[float] = None) -> dict:
        """v1.21.19 [P1-2] 支持结构覆盖率（可选）。

        structural_coverage：structural_amps 对 undecidable_aspects 的覆盖率。
        不传时按 None 处理。
        """
        qdist = max(0.0, min(1.0, 1.0 - clarity))
        improvement = self.last_qdist - qdist
        if improvement < self.min_improvement and len(self.qdist_history) >= 1:
            self.stall_streak += 1
        else:
            self.stall_streak = 0
        self.last_qdist = qdist
        self.qdist_history.append(qdist)
        self.structural_history.append(list(structural_amps))
        self.und_clarity_history.append(clarity)

        # v1.21.19 [P2-1] 已收敛通道的复核触发
        #   条件：已 converged，且本轮无新结构 + clarity 较上轮下降
        if self.converged:
            if (not structural_amps
                    and len(self.und_clarity_history) >= 2
                    and self.und_clarity_history[-1]
                    < self.und_clarity_history[-2]):
                self.needs_recheck = True
            elif structural_amps:
                self.needs_recheck = False

        return {"qdist": qdist, "improvement": improvement,
                "stall_streak": self.stall_streak,
                "structural_coverage": structural_coverage,
                "needs_recheck": self.needs_recheck}''',
))


# ---------- P2-1：ChannelTracker.get_state ----------
PATCHES.append((
    "P2-1 ChannelTracker.get_state 加 needs_recheck",
    r'''    def get_state(self) -> dict:
        return {
            "name": self.name,
            "stall_streak": self.stall_streak,
            "last_qdist": self.last_qdist,
            "converged": self.converged,
            "converged_layer": self.converged_layer,
            "qdist_history": list(self.qdist_history),
        }''',
    r'''    def get_state(self) -> dict:
        return {
            "name": self.name,
            "stall_streak": self.stall_streak,
            "last_qdist": self.last_qdist,
            "converged": self.converged,
            "converged_layer": self.converged_layer,
            "qdist_history": list(self.qdist_history),
            # v1.21.19 [P2-1]
            "needs_recheck": self.needs_recheck,
        }''',
))


# ---------- P1-2：Pool.add_undecidable ----------
PATCHES.append((
    "P1-2 Pool.add_undecidable 支持结构覆盖率",
    r'''    def add_undecidable(self, product: dict):
        """v1.21 [P0-2] 累积不可判定通道。"""
        if not self.undecidable_channel:
            self.undecidable_channel = {
                "structural_amps": [], "clarity_history": [], "last_clarity": 0.0,
            }
        clarity = 0.0
        try:
            clarity = float(product.get("clarity", 0.0))
        except (TypeError, ValueError):
            clarity = 0.0
        clarity = max(0.0, min(1.0, clarity))
        self.undecidable_channel["clarity_history"].append(clarity)
        self.undecidable_channel["last_clarity"] = clarity
        for sa in (product.get("structural_amps") or []):
            s = str(sa).strip()
            if s and not any(_similar(s, x, 0.85)
                             for x in self.undecidable_channel["structural_amps"]):
                self.undecidable_channel["structural_amps"].append(s[:200])''',
    r'''    def add_undecidable(self, product: dict,
                        und_aspects: Optional[List[str]] = None):
        """v1.21 [P0-2] 累积不可判定通道。

        v1.21.19 [P1-2] 新增：
          - und_aspects：评估阶段识别的不可判定方面列表（作分母）
          - struct_coverage_history / last_struct_coverage：结构覆盖率
        """
        if not self.undecidable_channel:
            self.undecidable_channel = {
                "structural_amps": [], "clarity_history": [],
                "last_clarity": 0.0,
                # v1.21.19 [P1-2]
                "und_aspects": [], "struct_coverage_history": [],
                "last_struct_coverage": 0.0,
            }
        # v1.21.19 [P1-2] 首次拿到 aspects 时写入
        if und_aspects and not self.undecidable_channel.get("und_aspects"):
            self.undecidable_channel["und_aspects"] = [
                str(x)[:120] for x in und_aspects if str(x).strip()
            ]
        clarity = 0.0
        try:
            clarity = float(product.get("clarity", 0.0))
        except (TypeError, ValueError):
            clarity = 0.0
        clarity = max(0.0, min(1.0, clarity))
        self.undecidable_channel["clarity_history"].append(clarity)
        self.undecidable_channel["last_clarity"] = clarity
        for sa in (product.get("structural_amps") or []):
            s = str(sa).strip()
            if s and not any(_similar(s, x, 0.85)
                             for x in self.undecidable_channel["structural_amps"]):
                self.undecidable_channel["structural_amps"].append(s[:200])
        # v1.21.19 [P1-2] 结构覆盖率
        aspects = self.undecidable_channel.get("und_aspects", [])
        if aspects:
            covered = sum(
                1 for asp in aspects
                if any(_similar(asp, sa, 0.6)
                       for sa in self.undecidable_channel["structural_amps"])
            )
            struct_cov = covered / len(aspects)
        else:
            struct_cov = 0.0
        self.undecidable_channel["struct_coverage_history"].append(struct_cov)
        self.undecidable_channel["last_struct_coverage"] = struct_cov''',
))


# ---------- P1-2 + P1-1：DGTF._pool_shape ----------
PATCHES.append((
    "P1-2/P1-1 DGTF._pool_shape 展示 refinement + 结构覆盖率",
    r'''        bits += [f"  ⚔️ {s.get('target', '')}（{s.get('quadrant', '')}）"
                 for s in pool.duel_suspensions[-limit:]
                 if s.get("status") in ("active", "stable")]
        # v1.21 [P0-2] 双通道摘要
        if pool.decidable_channel.get("last_coverage"):
            bits.append(f"  📗 可判定覆盖 {pool.decidable_channel['last_coverage']:.2f}")
        if pool.undecidable_channel.get("last_clarity"):
            bits.append(f"  📘 不可判定清晰度 {pool.undecidable_channel['last_clarity']:.2f}")
        body = "\n".join(bits)
        return f"{label}\n{body}" if body else f"{label}\n（空）"''',
    r'''        bits += [f"  ⚔️ {s.get('target', '')}（{s.get('quadrant', '')}）"
                 for s in pool.duel_suspensions[-limit:]
                 if s.get("status") in ("active", "stable")]
        # v1.21.19 [P1-1] 展示 refinement 痕迹
        refs = [r for r in (pool.refinements or [])][-limit:]
        for r in refs:
            bits.append(f"  ↻ 深入子问题[{r.get('sub_id')}]："
                        f"{r.get('how', '')[:40]}")
        # v1.21 [P0-2] 双通道摘要
        if pool.decidable_channel.get("last_coverage"):
            bits.append(f"  📗 可判定覆盖 {pool.decidable_channel['last_coverage']:.2f}")
        if pool.undecidable_channel.get("last_clarity"):
            bits.append(f"  📘 不可判定清晰度 {pool.undecidable_channel['last_clarity']:.2f}")
        # v1.21.19 [P1-2] 结构覆盖率
        if pool.undecidable_channel.get("last_struct_coverage"):
            bits.append(f"  📘 不可判定结构覆盖 "
                        f"{pool.undecidable_channel['last_struct_coverage']:.2f}")
        body = "\n".join(bits)
        return f"{label}\n{body}" if body else f"{label}\n（空）"''',
))


# ---------- P1-2：DGTF.run 双通道回流 ----------
PATCHES.append((
    "P1-2 DGTF.run 双通道回流传 und_aspects",
    r'''        # v1.21 [P0-2] 双通道回流（只 entry=="1" 有内容）
        if view.decidable_product:
            pool.add_decidable(view.decidable_product)
        if view.undecidable_product:
            pool.add_undecidable(view.undecidable_product)''',
    r'''        # v1.21 [P0-2] 双通道回流（只 entry=="1" 有内容）
        if view.decidable_product:
            pool.add_decidable(view.decidable_product)
        if view.undecidable_product:
            # v1.21.19 [P1-2] 传入 und_aspects 以计算结构覆盖率
            und_aspects = []
            if self.decidability_result:
                und_aspects = self.decidability_result.get(
                    "undecidable_aspects", []) or []
            pool.add_undecidable(view.undecidable_product,
                                 und_aspects=und_aspects)''',
))


# ---------- P3-1：_parse_subs 加 depth ----------
PATCHES.append((
    "P3-1 _parse_subs 加 depth",
    r'''            out.append({"id": sid, "question": q[:200], "weight": w,
                         "decidability": dec, "status": "open"})''',
    r'''            out.append({"id": sid, "question": q[:200], "weight": w,
                         "decidability": dec, "status": "open",
                         "depth": 1.0})   # v1.21.19 [P3-1]''',
))


# ---------- P3-1：_decompose_koan 加 depth ----------
PATCHES.append((
    "P3-1 _decompose_koan 加 depth",
    r'''            out.append({"id": len(out) + 1, "dimension": dim[:100],
                         "question": dim[:100], "weight": 1.0,
                         "decidability": "undecidable",
                         "why_undecidable": str(d.get("why_undecidable", ""))[:150],
                         "what_can_probe": str(d.get("what_can_probe", ""))[:150]})''',
    r'''            out.append({"id": len(out) + 1, "dimension": dim[:100],
                         "question": dim[:100], "weight": 1.0,
                         "decidability": "undecidable",
                         "depth": 1.0,   # v1.21.19 [P3-1]
                         "why_undecidable": str(d.get("why_undecidable", ""))[:150],
                         "what_can_probe": str(d.get("what_can_probe", ""))[:150]})''',
))


# ---------- P3-1：_probe_research schema engagements 加 depth ----------
PATCHES.append((
    "P3-1 _probe_research schema engagements 加 depth",
    r'''            '"engagements":[{"sub_id":1,"how":"≤40字"}],'
            '"deferrals":[{"sub_id":3,"reason":"≤40字",''',
    r'''            '"engagements":[{"sub_id":1,"how":"≤40字","depth":0.7}],'
            '"deferrals":[{"sub_id":3,"reason":"≤40字",''',
))


# ---------- P3-1：_probe_research 说明加 depth ----------
PATCHES.append((
    "P3-1 _probe_research 说明 engagements depth",
    r'''            "4. engagements：**至少推进一件**。写你这层真正处理的子问题（用 sub_id）。\n"
            "5. deferrals：暂缓的子问题。**必须给 revisit_condition**。\n"''',
    r'''            "4. engagements：**至少推进一件**。写你这层真正处理的子问题（用 sub_id）。\n"
            "   depth（0.0-1.0）可选填：1.0=完整回答；0.7=回答了但还有未消化的；\n"
            "   0.4=只碰了一下。不填默认 1.0。对已 answered 子问题的再次推进，\n"
            "   depth 表示本次推进的增量。\n"
            "5. deferrals：暂缓的子问题。**必须给 revisit_condition**。\n"''',
))


# ---------- P1-2：run_layer 注入 decidability_result ----------
PATCHES.append((
    "P1-2 run_layer 注入 decidability_result",
    r'''                view = DGTF(entry, self.llm, self.config).run(
                    make_inp(seeds, role, layer_no), pool)
                # v1.21 把全局可判定性结果注入（研究层需要）
                if entry == "1":
                    view.errors = list(view.errors)''',
    r'''                dg = DGTF(entry, self.llm, self.config)
                dg.decidability_result = self.decidability_result
                view = dg.run(make_inp(seeds, role, layer_no), pool)
                if entry == "1":
                    view.errors = list(view.errors)''',
))


# ---------- P1-1：run_layer 债务统计加 refined ----------
PATCHES.append((
    "P1-1 run_layer 债务统计加 refined",
    r'''                    if any(st[k] for k in ("new", "handled", "escalated",
                                           "answered")):
                        self.vp(f"   ⏳ 债务：新增{st['new']} 确认{st['confirmed']} "
                                f"清偿{st['handled']} 升级{st['escalated']} "
                                f"回答{st['answered']}")''',
    r'''                    if any(st[k] for k in ("new", "handled", "escalated",
                                           "answered", "refined")):
                        self.vp(f"   ⏳ 债务：新增{st['new']} 确认{st['confirmed']} "
                                f"清偿{st['handled']} 升级{st['escalated']} "
                                f"回答{st['answered']} 深入{st['refined']}")''',
))


# ---------- P1-2 + P2-1：run_layer 不可判定通道更新 ----------
PATCHES.append((
    "P1-2/P2-1 run_layer 不可判定通道更新",
    r'''                        # 不可判定通道：独立追踪，不受 cov 影响
                        if view.undecidable_product:
                            und_clarity = float(
                                view.undecidable_product.get("clarity", 0.0) or 0.0)
                            und_amps = list(
                                view.undecidable_product.get("structural_amps") or [])
                        else:
                            und_clarity = 0.0
                            und_amps = []
                        self.und_tracker.update_undecidable(und_amps, und_clarity)
                        if (len(und_amps) >= 2 and und_clarity >= 0.6
                                and not self.und_tracker.converged):
                            self.und_tracker.mark_converged(layer_no)
                            self.vp(f"   📘 不可判定通道收敛（第 {layer_no} 圈）")''',
    r'''                        # 不可判定通道：独立追踪，不受 cov 影响
                        if view.undecidable_product:
                            und_clarity = float(
                                view.undecidable_product.get("clarity", 0.0) or 0.0)
                            und_amps = list(
                                view.undecidable_product.get("structural_amps") or [])
                        else:
                            und_clarity = 0.0
                            und_amps = []
                        # v1.21.19 [P1-2] 取结构覆盖率
                        struct_cov = (self.pools["1"].undecidable_channel
                                      .get("last_struct_coverage"))
                        self.und_tracker.update_undecidable(
                            und_amps, und_clarity, struct_cov)
                        if (len(und_amps) >= 2 and und_clarity >= 0.6
                                and not self.und_tracker.converged):
                            self.und_tracker.mark_converged(layer_no)
                            self.vp(f"   📘 不可判定通道收敛（第 {layer_no} 圈）")
                        # v1.21.19 [P1-2] 打印结构覆盖率
                        if struct_cov is not None:
                            self.vp(f"   📘 不可判定结构覆盖率 "
                                    f"{struct_cov:.0%}"
                                    f"（新结构 {len(und_amps)} 条）")
                        # v1.21.19 [P2-1] 复核提示
                        if self.und_tracker.needs_recheck:
                            self.vp("   ⚠️ 不可判定通道已收敛但停滞"
                                    "（结构连续为空 + clarity 下降）")''',
))


# ---------- P1-1：run_layer 合并 refinements ----------
PATCHES.append((
    "P1-1 run_layer 合并 refinements 到 view",
    r'''                if entry == "both":
                    view.duel_suspensions = [dict(s)
                                             for s in self.pools["both"].duel_suspensions]
            if "self" in self.channels and view is not None:''',
    r'''                if entry == "both":
                    view.duel_suspensions = [dict(s)
                                             for s in self.pools["both"].duel_suspensions]
                # v1.21.19 [P1-1] 跨圈合并 refinement
                view.refinements = [dict(r)
                                    for r in self.pools[entry].refinements]
            if "self" in self.channels and view is not None:''',
))


# ---------- P1-1：save_result 渲染 refinements ----------
PATCHES.append((
    "P1-1 save_result 渲染 refinements",
    r'''            if v.get("engagements"):
                f.write("\n**本层碰了**：\n")
                for e in v["engagements"]:
                    f.write(f"- {e.get('target','')}：{e.get('how','')}\n")
            if v.get("suspensions"):''',
    r'''            if v.get("engagements"):
                f.write("\n**本层碰了**：\n")
                for e in v["engagements"]:
                    f.write(f"- {e.get('target','')}：{e.get('how','')}\n")
            # v1.21.19 [P1-1] 深入子问题
            if v.get("refinements"):
                f.write("\n**深入子问题**（对已回答子问题的再次推进）：\n")
                for rp in v["refinements"]:
                    f.write(f"- 子问题[{rp.get('sub_id')}] "
                            f"{rp.get('sub_question','')}："
                            f"{rp.get('how','')}"
                            f"（第 {rp.get('layer','?')} 圈）\n")
            if v.get("suspensions"):''',
))


# ============================================================
# 版本号 + docstring 更新（动态生成）
# ============================================================
def make_version_patches(old_ver: str, new_ver: str):
    """返回 2 个动态补丁：(docstring 更新, __version__ 更新)"""
    patches = []

    # 头部 docstring：在旧版本名之前插入新版本块
    old_header = (
        '"""\n\n'
        f'元 DGTF · v1.21.7\n\n'
        'v1.21.6相对 v1.21.6 的改动：'
    )
    new_header = (
        '"""\n\n'
        f'元 DGTF · v{new_ver}\n\n'
        f'v{new_ver} 相对 v{old_ver} 的改动（研究层 9 条优化）：\n'
        '\n'
        '  [P0-1] 跨圈合并打印用实际圈数（不再是计划圈数）\n'
        '  [P0-2] 停止理由聚合显示（多条件命中同时列出）\n'
        '  [P0-3] 债务终局清算日志透明化（停止时提示还剩几笔）\n'
        '  [P1-1] refinement：对已 answered 子问题的再次推进留痕\n'
        '  [P1-2] 不可判定通道新增结构覆盖率（structural_amps / und_aspects）\n'
        '  [P2-1] 不可判定通道 converged 可复核（needs_recheck）\n'
        '  [P2-2] is_stalled() 纳入停止判断（双通道均停滞）\n'
        '  [P3-1] 覆盖率按 depth 加权（LLM 不填则行为不变）\n'
        '  [P3-2] 已含在 P1-1（重复推进 vs 深入推进按相似度区分）\n'
        '\n'
        'v1.21.6相对 v1.21.6 的改动：'
    )
    patches.append(("版本号 docstring 头部更新", old_header, new_header))

    # __version__ 字符串
    old_v = f'__version__ = "{old_ver}"'
    new_v = f'__version__ = "{new_ver}"'
    patches.append((f"__version__ {old_ver} → {new_ver}", old_v, new_v))

    return patches


# ============================================================
# 主流程
# ============================================================
def main():
    if len(sys.argv) < 2:
        print("用法: python bump_and_patch.py <源文件>")
        print("例如: python bump_and_patch.py 元DGTF-V1.21.18.py")
        sys.exit(1)

    src = Path(sys.argv[1])
    if not src.exists():
        print(f"✗ 源文件不存在: {src}")
        sys.exit(1)

    text = src.read_text(encoding="utf-8")

    # 检测版本
    m = re.search(r'^__version__\s*=\s*["\']([\d.]+)["\']',
                  text, re.MULTILINE)
    if not m:
        print("✗ 未找到 __version__ 定义")
        sys.exit(1)
    old_ver = m.group(1)
    new_ver = bump_patch(old_ver)
    print(f"源文件: {src}")
    print(f"版本:   {old_ver} → {new_ver}")

    # 目标文件名
    dst = new_filename(src, old_ver, new_ver)
    if dst.exists():
        print(f"\n✗ 目标文件已存在: {dst}")
        print("   请删除或重命名后重试（不覆盖任何文件）")
        sys.exit(1)
    print(f"输出:   {dst}")
    print()

    # 拼装补丁：先版本号，再功能
    all_patches = make_version_patches(old_ver, new_ver) + PATCHES

    # 逐个应用
    failed = []
    for i, (name, old, new) in enumerate(all_patches, 1):
        n = text.count(old)
        if n == 0:
            failed.append((i, name, "未找到匹配"))
            print(f"✗ [{i:02d}] {name} — 未找到匹配")
            continue
        if n > 1:
            failed.append((i, name, f"匹配 {n} 次（预期 1 次）"))
            print(f"✗ [{i:02d}] {name} — 匹配 {n} 次（预期 1 次）")
            continue
        text = text.replace(old, new, 1)
        print(f"✓ [{i:02d}] {name}")

    if failed:
        print("\n" + "=" * 60)
        print("以下补丁块失败，未写出任何文件：")
        for i, name, reason in failed:
            print(f"  ✗ [{i:02d}] {name}: {reason}")
        print("=" * 60)
        print("\n请确认源文件是 元DGTF-V1.21.18 的原始未改动版本。")
        print("源文件保持原样，未做任何写入。")
        sys.exit(1)

    # 写出新文件
    dst.write_text(text, encoding="utf-8")
    print(f"\n已写出新文件: {dst}")

    # py_compile 校验
    try:
        py_compile.compile(str(dst), doraise=True)
        print("✓ 语法校验通过")
    except py_compile.PyCompileError as e:
        dst.unlink()
        print(f"\n✗ 语法校验失败，已删除新文件：{e}")
        print("   源文件未受影响。")
        sys.exit(1)

    print("\n" + "=" * 60)
    print(f"✅ 完成：{src.name} → {dst.name}")
    print(f"   源文件未被修改")
    print("=" * 60)
    print("\n下一步：")
    print(f"  python {dst.name}")
    print("\n冒烟测试观察点（route=1, rounds=3）：")
    print("  · '深入子问题' 段（refinement 痕迹）")
    print("  · '📘 不可判定结构覆盖率 X%（新结构 N 条）'")
    print("  · '🧺 跨圈合并... 覆盖 N 圈'（N 为实际圈数）")
    print("  · '⏹ 螺旋停止：... + 研究层双通道均收敛，螺旋停止'")
    print("  · '📋 研究螺旋停止时仍有 N 笔延迟债务，进入终局清算'")


if __name__ == "__main__":
    main()