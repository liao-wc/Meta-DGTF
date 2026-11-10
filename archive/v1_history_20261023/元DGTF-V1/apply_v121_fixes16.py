#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes16.py · v1.21.14

三件事：

  [A] 极性接通（3 落点）
      A1 · _pool_text 显示 [pol] 前缀 → 后续 LLM 能看到
      A2 · select_probe_focus 极性加权 → 明确的极性算 2 分
      A3 · _quality_check 加 polarity_all_same 线索

  [B] 极性改为每圈评估
      re_eval_every_n: 2 → 1，去掉 fixes15 加的"有新增才跑"条件

  [C] 每个动作可开关
      DEFAULT_CONFIG 加 actions 段（15 个动作）
      各调用点用 _action_on() 包裹
      output.plain_speak / layer_summary / self_check 作为向后兼容别名

生成策略：读源文件 → 写到新版本号文件，源文件不动。
"""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple

PATCHES: List[Tuple[str, str, str, Optional[str]]] = []

# ── C1 · DEFAULT_CONFIG 加 actions 段 ──
PATCHES.append((
    "C1 · DEFAULT_CONFIG 加 actions 段",
    '''    # v1.21 [P0-fix] 合并原 V1.20.2 重复的 "probe" 键
    "probe": {''',
    '''    # v1.21.14 [fixes16] 每个动作可开关
    "actions": {
        "assess_decidability": True,
        "decompose_question": True,
        "re_anchor": True,
        "expand_yin": True,
        "expand_yang": True,
        "dual_judge": True,
        "ing": True,
        "he": True,
        "phase_probe": True,
        "manifest": True,
        "self_check": True,
        "plain_speak": False,
        "summarize_views": False,
        "re_evaluate_pool": True,
        "settle_research": True,
    },
    # v1.21 [P0-fix] 合并原 V1.20.2 重复的 "probe" 键
    "probe": {''',
    '"actions": {',
))

# ── B1 · re_eval_every_n 2 → 1 ──
PATCHES.append((
    "B1 · re_eval_every_n 2 → 1（每圈评估）",
    '''        "re_eval_every_n": 2,''',
    '''        "re_eval_every_n": 1,   # v1.21.14 [fixes16] 每圈都评估''',
    "v1.21.14 [fixes16] 每圈都评估",
))

# ── C2 · 加 _action_on helper ──
PATCHES.append((
    "C2 · 加 _action_on helper",
    '''def _spiral_for(config: dict, entry: str) -> dict:''',
    '''_ACTION_ALIASES = {
    "self_check": "self_check",
    "plain_speak": "plain_speak",
    "summarize_views": "layer_summary",
}


def _action_on(config: dict, name: str, default: bool = True) -> bool:
    """v1.21.14 [fixes16] 统一读动作开关。

    优先级：actions 段 > output 段（经别名映射）> 默认值。
    """
    a = (config.get("actions") or {})
    if name in a:
        return bool(a[name])
    o = (config.get("output") or {})
    alias = _ACTION_ALIASES.get(name, name)
    if alias in o:
        return bool(o[alias])
    return default


def _spiral_for(config: dict, entry: str) -> dict:''',
    "v1.21.14 [fixes16] 统一读动作开关",
))

# ── C3 · assess_decidability 调用点 ──
PATCHES.append((
    "C3 · assess_decidability 开关",
    '''        # v1.21 [P0-1] 全局可判定性评估（调度器职责）
        self.vp(f"\\n{'─'*60}\\n🧭 全局可判定性评估 ...")
        self.decidability_result = self._assess_decidability(question)
        status = self.decidability_result.get("decidability", "decidable")''',
    '''        # v1.21 [P0-1] 全局可判定性评估（调度器职责）
        if _action_on(self.config, "assess_decidability"):
            self.vp(f"\\n{'─'*60}\\n🧭 全局可判定性评估 ...")
            self.decidability_result = self._assess_decidability(question)
        else:
            self.decidability_result = {
                "decidability": "decidable", "reason": "动作已关闭",
                "features": [], "decidable_aspects": [],
                "undecidable_aspects": []}
            self.vp(f"\\n{'─'*60}\\n🧭 全局可判定性评估：已关闭（默认 decidable）")
        status = self.decidability_result.get("decidability", "decidable")''',
    "全局可判定性评估：已关闭",
))

# ── C4 · decompose_question 调用点 ──
PATCHES.append((
    "C4 · decompose_question 开关",
    '''            # 研究层前置：问题分解
            if entry == "1" and not self.pools["1"].sub_questions:''',
    '''            # 研究层前置：问题分解
            if (entry == "1"
                    and not self.pools["1"].sub_questions
                    and _action_on(self.config, "decompose_question")):''',
    '_action_on(self.config, "decompose_question")',
))

# ── C5 · re_anchor 调用点 ──
PATCHES.append((
    "C5 · re_anchor 开关",
    '''        # 第 1 步：锚点重述
        view.anchor, anchor_untouched = self._re_anchor(inp, pool)''',
    '''        # 第 1 步：锚点重述
        if _action_on(self.config, "re_anchor"):
            view.anchor, anchor_untouched = self._re_anchor(inp, pool)
        else:
            if self.entry in ("both", "all") and inp.root_question:
                view.anchor = inp.root_question.strip()
            elif inp.is_base:
                view.anchor = (inp.question or "")[:120]
            else:
                view.anchor = (inp.root_question or "")[:120]
            anchor_untouched = []
            self.vp("   🪞 锚点重述：已关闭（用透传/原文）")''',
    "锚点重述：已关闭",
))

# ── C6 · expand_from_question 阴/阳开关 ──
PATCHES.append((
    "C6 · _expand_from_question 阴阳开关",
    '''        for label, prompt in order:
            self.vp(f"\\n💧 [{label}视角]")
            user = (
                f"【原始问题】\\n{question}\\n\\n"''',
    '''        for label, prompt in order:
            key = "expand_yin" if label == "阴" else "expand_yang"
            if not _action_on(self.config, key):
                self.vp(f"\\n💧 [{label}视角] 已关闭")
                continue
            self.vp(f"\\n💧 [{label}视角]")
            user = (
                f"【原始问题】\\n{question}\\n\\n"''',
    '{label}视角] 已关闭',
))

# ── C7 · expand_from_views 阴/阳开关 ──
PATCHES.append((
    "C7 · _expand_from_views 阴阳开关",
    '''        for label, prompt in order:
            self.vp(f"\\n💧 [{label}视角]")
            anchor_block = (
                "【原始问题 · 本层锚点（透传，不重写）】\\n"''',
    '''        for label, prompt in order:
            key = "expand_yin" if label == "阴" else "expand_yang"
            if not _action_on(self.config, key):
                self.vp(f"\\n💧 [{label}视角] 已关闭")
                continue
            self.vp(f"\\n💧 [{label}视角]")
            anchor_block = (
                "【原始问题 · 本层锚点（透传，不重写）】\\n"''',
    None,
))

# ── C8 · dual_judge 开关 ──
PATCHES.append((
    "C8 · dual_judge 开关",
    '''        # 第 3 步：对偶判断
        candidates = self._dual_judge(candidates, inp, view.anchor, view)''',
    '''        # 第 3 步：对偶判断
        if _action_on(self.config, "dual_judge"):
            candidates = self._dual_judge(candidates, inp, view.anchor, view)
        else:
            self.vp("   🔮 对偶判断：已关闭（全部候选 position=0）")''',
    "对偶判断：已关闭",
))

# ── C9 · ing 开关 ──
PATCHES.append((
    "C9 · ing 开关",
    '''        # 第 4 步：ing 对撞
        try:
            view.collision = self._ing(candidates, inp, view.anchor, view)
            self.vp(f"   🔥 ing 输出 {len(view.collision)} 字")
        except Exception as e:
            view.add_error("ing", e)
            view.collision = ""
            self.vp(f"   ✗ ing 失败：{e}")''',
    '''        # 第 4 步：ing 对撞
        if _action_on(self.config, "ing"):
            try:
                view.collision = self._ing(candidates, inp, view.anchor, view)
                self.vp(f"   🔥 ing 输出 {len(view.collision)} 字")
            except Exception as e:
                view.add_error("ing", e)
                view.collision = ""
                self.vp(f"   ✗ ing 失败：{e}")
        else:
            view.collision = "（此处未生）"
            self.vp("   🔥 ing 对撞：已关闭")''',
    "ing 对撞：已关闭",
))

# ── C10 · he 开关 ──
PATCHES.append((
    "C10 · he 开关",
    '''        # 第 5 步：& 沉淀
        try:
            amps, threads, meta, extra = self._he(
                view.collision, amp_cands, pool)
        except Exception as e:
            view.add_error("&", e)
            amps, threads, meta, extra = [], [], [], {}''',
    '''        # 第 5 步：& 沉淀
        if _action_on(self.config, "he"):
            try:
                amps, threads, meta, extra = self._he(
                    view.collision, amp_cands, pool)
            except Exception as e:
                view.add_error("&", e)
                amps, threads, meta, extra = [], [], [], {}
        else:
            amps, threads, meta, extra = [], [], [], {}
            self.vp("   & 沉淀：已关闭")''',
    "& 沉淀：已关闭",
))

# ── C11 · phase_probe 开关 ──
PATCHES.append((
    "C11 · phase_probe 开关",
    '''        # 第 6 步：探针回归
        try:
            view.probes = self._phase_probe(view, inp, pool)
            if view.probes:
                self.vp(f"   🌱 探针回归 {len(view.probes)} 个自问")
            else:
                self.vp("   🌱 探针回归：此处无自问可回归（允许空）")
        except Exception as e:
            view.add_error("探针回归", e)
            view.probes = []
            self.vp(f"   ✗ 探针回归失败：{e}")''',
    '''        # 第 6 步：探针回归
        if _action_on(self.config, "phase_probe"):
            try:
                view.probes = self._phase_probe(view, inp, pool)
                if view.probes:
                    self.vp(f"   🌱 探针回归 {len(view.probes)} 个自问")
                else:
                    self.vp("   🌱 探针回归：此处无自问可回归（允许空）")
            except Exception as e:
                view.add_error("探针回归", e)
                view.probes = []
                self.vp(f"   ✗ 探针回归失败：{e}")
        else:
            view.probes = []
            self.vp("   🌱 探针回归：已关闭")''',
    "探针回归：已关闭",
))

# ── C12 · manifest 开关 ──
PATCHES.append((
    "C12 · manifest 开关",
    '''        # 第 6 步：view 生成
        view.manifest = self._manifest(view, inp)
        if view.manifest:
            self.vp(f"   🌕 view 显形 {len(view.manifest)} 字")''',
    '''        # 第 6 步：view 生成
        if _action_on(self.config, "manifest"):
            view.manifest = self._manifest(view, inp)
            if view.manifest:
                self.vp(f"   🌕 view 显形 {len(view.manifest)} 字")
        else:
            view.manifest = "（manifest 动作已关闭）"
            self.vp("   🌕 view 生成：已关闭")''',
    "view 生成：已关闭",
))

# ── C13 · self_check 改用 _action_on ──
PATCHES.append((
    "C13 · self_check 改用 _action_on",
    '''        # [动作 3] self-check
        # v1.21.13 [fixes15-B1]：只在 quality_flags 非空时跑
        if self.do_self_check and view.quality_flags:''',
    '''        # [动作 3] self-check
        # v1.21.13 [fixes15-B1]：只在 quality_flags 非空时跑
        # v1.21.14 [fixes16]：改用 _action_on（actions 段优先）
        if (_action_on(self.config, "self_check")
                and view.quality_flags):''',
    'v1.21.14 [fixes16]：改用 _action_on（actions 段优先）',
))

# ── C14 · plain_speak 改用 _action_on ──
PATCHES.append((
    "C14 · plain_speak 改用 _action_on",
    '''                    # v1.21.13 [fixes15-A1] 大白话改为开关控制（默认关）
                    if (view.manifest
                            and view.manifest != "（此处未生）"
                            and self.config["output"].get(
                                "plain_speak", False)):''',
    '''                    # v1.21.13 [fixes15-A1] 大白话改为开关控制（默认关）
                    # v1.21.14 [fixes16]：改用 _action_on
                    if (view.manifest
                            and view.manifest != "（此处未生）"
                            and _action_on(self.config, "plain_speak", False)):''',
    '_action_on(self.config, "plain_speak", False)',
))

# ── C15 · summarize_views 改用 _action_on ──
PATCHES.append((
    "C15 · summarize_views 改用 _action_on",
    '''            # v1.21.13 [fixes15-A1] 全层总结改为开关控制（默认关）
            if (view is not None
                    and views_per_round
                    and self.verbose
                    and self.config["output"].get("layer_summary", False)):''',
    '''            # v1.21.13 [fixes15-A1] 全层总结改为开关控制（默认关）
            # v1.21.14 [fixes16]：改用 _action_on（summarize_views → layer_summary 别名）
            if (view is not None
                    and views_per_round
                    and self.verbose
                    and _action_on(self.config, "summarize_views", False)):''',
    '_action_on(self.config, "summarize_views", False)',
))

# ── B2 · 极性重估调用点：去掉"有新增才跑" + 加 _action_on ──
PATCHES.append((
    "B2 · 极性重估改为每圈跑 + 开关",
    '''                # v1.21 [P1-1] 极性重估（每 N 圈一次）
                # v1.21.13 [fixes15-B2] 只在本圈有 &/线头新增时才跑
                cur_amps_now = [str(a.get("desc", "")) for a in pool.amps]
                cur_threads_now = [str(t.get("desc", "")) for t in pool.threads]
                added_amps_now = [d for d in cur_amps_now
                                  if not any(_similar(d, x, 0.85)
                                             for x in snap_amps)]
                added_threads_now = [d for d in cur_threads_now
                                     if not any(_similar(d, x, 0.85)
                                                for x in snap_threads)]
                re_eval_n = int(sp.get("re_eval_every_n", 2))
                if (re_eval_n > 0
                        and layer_no % re_eval_n == 0
                        and (added_amps_now or added_threads_now)):
                    moved = self._re_evaluate_pool(entry, pool, layer_no)
                    if moved is None:
                        self.vp("   🔄 极性重估：不适用"
                                "（池为空或条目不足）")
                    elif moved < 0:
                        self.vp("   🔄 极性重估：失败"
                                "（LLM 调用失败，已记日志）")
                    elif moved == 0:
                        self.vp("   🔄 极性重估：无变化")
                    else:
                        self.vp(f"   🔄 极性重估：移动 {moved} 条")''',
    '''                # v1.21 [P1-1] 极性重估
                # v1.21.14 [fixes16]：改为每圈跑；去掉 fixes15-B2 的"有新增才跑"；
                #                   加 _action_on 开关
                if _action_on(self.config, "re_evaluate_pool"):
                    re_eval_n = int(sp.get("re_eval_every_n", 1))
                    if re_eval_n > 0 and layer_no % re_eval_n == 0:
                        moved = self._re_evaluate_pool(entry, pool, layer_no)
                        if moved is None:
                            self.vp("   🔄 极性重估：不适用"
                                    "（池为空或条目不足）")
                        elif moved < 0:
                            self.vp("   🔄 极性重估：失败"
                                    "（LLM 调用失败，已记日志）")
                        elif moved == 0:
                            self.vp("   🔄 极性重估：无变化")
                        else:
                            self.vp(f"   🔄 极性重估：移动 {moved} 条")''',
    "v1.21.14 [fixes16]：改为每圈跑",
))

# ── C16 · settle_research 开关 ──
PATCHES.append((
    "C16 · settle_research 开关",
    '''            if entry == "1" and self.pools["1"].deferrals:
                stl = self._settle_research(max(1, rounds_n))''',
    '''            if (entry == "1"
                    and self.pools["1"].deferrals
                    and _action_on(self.config, "settle_research")):
                stl = self._settle_research(max(1, rounds_n))''',
    '_action_on(self.config, "settle_research")',
))

# ── A1 · _pool_text 显示 polarity ──
PATCHES.append((
    "A1 · _pool_text 显示 [pol] 前缀",
    '''        if pool.amps:
            lines.append("& 印记：")
            for a in pool.amps[-8:]:
                lines.append(f"  - {a.get('desc','')}")
        if pool.threads:
            lines.append("悬空线头：")
            for t in pool.threads[-8:]:
                lines.append(f"  - {t.get('desc','')}")''',
    '''        if pool.amps:
            lines.append("& 印记：")
            for a in pool.amps[-8:]:
                pol = str(a.get("polarity", "")).strip()
                tag = f"[{pol}] " if pol else ""
                lines.append(f"  - {tag}{a.get('desc','')}")
        if pool.threads:
            lines.append("悬空线头：")
            for t in pool.threads[-8:]:
                pol = str(t.get("polarity", "")).strip()
                tag = f"[{pol}] " if pol else ""
                lines.append(f"  - {tag}{t.get('desc','')}")''',
    "v1.21.14 [fixes16] 池里加极性前缀",
))

# ── A2 · select_probe_focus 极性加权 ──
PATCHES.append((
    "A2a · select_probe_focus 极性加权（结构）",
    '''    amp_kw = set()
    for a in (pool.amps or []):
        amp_kw |= _kw(a.get("desc", ""), 6)
    q_kw = set(key_terms or []) | _kw(anchor or "", 8)''',
    '''    # v1.21.14 [fixes16] 极性加权：极性明确的 & 计入时分数翻倍
    amp_entries: List[Tuple[set, str]] = []
    for a in (pool.amps or []):
        kws = _kw(a.get("desc", ""), 6)
        if kws:
            amp_entries.append((kws, str(a.get("polarity", ""))))
    q_kw = set(key_terms or []) | _kw(anchor or "", 8)

    def _amp_weighted_score(it):
        kws = _kw(it["text"], 12)
        score = 0
        for entry_kws, pol in amp_entries:
            if kws & entry_kws:
                score += 2 if pol in ("0", "1") else 1
        return score''',
    "v1.21.14 [fixes16] 极性加权",
))

PATCHES.append((
    "A2b · select_probe_focus take 用加权分数",
    '''    take(lambda it: len(_kw(it["text"], 12) & amp_kw))
    take(lambda it: len(_kw(it["text"], 12) & q_kw))
    take(lambda it: fresh(it["text"]))''',
    '''    take(_amp_weighted_score)
    take(lambda it: len(_kw(it["text"], 12) & q_kw))
    take(lambda it: fresh(it["text"]))''',
    "take(_amp_weighted_score)",
))

# ── A3a · _quality_check 加 polarity_all_same ──
PATCHES.append((
    "A3a · _quality_check 加 polarity_all_same",
    '''            if not has_touch:
                flags.append("probe_no_target_covered")

        return flags''',
    '''            if not has_touch:
                flags.append("probe_no_target_covered")

        # v1.21.14 [fixes16] 池极性全同检测
        pool_pols = [str(a.get("polarity", "")).strip()
                     for a in pool.amps if a.get("polarity")]
        pool_pols = [p for p in pool_pols if p in ("0", "1", "both")]
        if len(pool_pols) >= 3 and len(set(pool_pols)) == 1:
            flags.append(f"polarity_all_same({pool_pols[0]})")

        return flags''',
    "v1.21.14 [fixes16] 池极性全同检测",
))

# ── A3b · _quality_verdict 加分支 ──
PATCHES.append((
    "A3b · _quality_verdict 加 polarity_all_same 分支",
    '''        if has("probe_return_empty"):
            return "有 & / 线头带不走，但探针回归没生发出能指回问题的自问"
        return "、".join(flags)''',
    '''        if has("probe_return_empty"):
            return "有 & / 线头带不走，但探针回归没生发出能指回问题的自问"
        # v1.21.14 [fixes16] 极性全同
        pol_flags = [f for f in flags if f.startswith("polarity_all_same")]
        if pol_flags:
            return (f"池中 & 极性全同（{pol_flags[0]}）——"
                    f"可能本轮都偏一侧")
        return "、".join(flags)''',
    "池中 & 极性全同",
))

# ── 版本号 ──
PATCHES.append((
    "V · __version__ 升到 1.21.14",
    None,
    "__version__ = \"1.21.14\"",
    None,
))

VERSION_TARGET = "1.21.14"


def apply_patches(text: str) -> Tuple[str, list, list]:
    applied, skipped, failed = [], [], []
    for entry in PATCHES:
        if len(entry) == 3:
            name, old, new = entry
            marker = None
        else:
            name, old, new, marker = entry
        if old is None and name.startswith("V ·"):
            new_text, n = re.subn(
                r'__version__\s*=\s*"[0-9.]+"',
                f'__version__ = "{VERSION_TARGET}"',
                text, count=1)
            if n:
                text = new_text
                applied.append(name)
            else:
                failed.append(name)
            continue
        if marker and marker in text:
            skipped.append(name)
            continue
        if old not in text:
            if new in text:
                skipped.append(name)
                continue
            failed.append(name)
            continue
        cnt = text.count(old)
        if cnt > 1:
            failed.append(f"{name}（锚点出现 {cnt} 次，不唯一）")
            continue
        text = text.replace(old, new, 1)
        applied.append(name)
    return text, applied, skipped + failed


def _extract_version(text: str) -> Optional[str]:
    m = re.search(r'__version__\s*=\s*"([0-9]+(?:\.[0-9]+)*)"', text)
    return m.group(1) if m else None


def _make_out_path(src: Path, new_version: str,
                   explicit: Optional[str]) -> Path:
    if explicit:
        return Path(explicit)
    d = src.parent
    base = f"元DGTF-V{new_version}"
    out = d / f"{base}.py"
    if out.exists() and out.resolve() != src.resolve():
        for i in range(1, 100):
            cand = d / f"{base}-{i}.py"
            if not cand.exists():
                return cand
    if out.resolve() == src.resolve():
        for i in range(1, 100):
            cand = d / f"{base}-{i}.py"
            if not cand.exists():
                return cand
    return out


def main():
    ap = argparse.ArgumentParser(
        description="fixes16：极性接通 + 每圈评估 + 动作开关 · 生成新版本")
    ap.add_argument("target", help="源文件路径，例如 元DGTF-V1.21.13.py")
    ap.add_argument("-o", "--output", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    path = Path(args.target)
    if not path.exists():
        print(f"✗ 找不到文件：{path}", file=sys.stderr)
        sys.exit(1)

    orig = path.read_text(encoding="utf-8")
    new_text, applied, problems = apply_patches(orig)

    print(f"源文件：{path}")
    print(f"补丁总数：{len(PATCHES)}")
    print(f"已应用  ：{len(applied)}")
    for n in applied:
        print(f"   ✓ {n}")
    if problems:
        print(f"\n未应用  ：{len(problems)}")
        for n in problems:
            print(f"   ✗ {n}")
        print("\n中止：锚点不匹配，未生成任何文件。")
        sys.exit(2)

    new_version = _extract_version(new_text) or "unknown"
    out_path = _make_out_path(path, new_version, args.output)

    print(f"\n新版本号：{new_version}")
    print(f"输出文件：{out_path}")
    print(f"（源文件保持不变）")

    if args.dry_run:
        print("\n[dry-run] 未写文件。")
        return

    if out_path.exists():
        print(f"\n✗ 输出文件已存在：{out_path}")
        sys.exit(2)

    out_path.write_text(new_text, encoding="utf-8")
    print(f"\n已生成：{out_path}")
    print("\n验证：")
    print(f'  python {out_path.name}')
    print("  期望：")
    print("    · 池摘要里 & 带 [0] / [1] / [both] 前缀")
    print("    · 每圈都跑极性重估（不再等新增）")
    print("    · 关闭某动作：修改 dgtf_config.yaml 的 actions 段")


if __name__ == "__main__":
    main()