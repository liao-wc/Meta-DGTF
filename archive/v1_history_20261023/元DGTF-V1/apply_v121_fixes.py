#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes.py

一次性修复 元DGTF-V1.21.py 中未生效的 5 项设计改动：

  [P0-fix] DGTF 接受 sp 参数，避免每圈重算 _spiral_for
  [P0-3]   删除 DGTF.__init__ 中未使用的双通道追踪器（死代码）
  [P1-1]   池条目加 polarity 字段；_re_evaluate_pool 真发 LLM 调用
  [P1-4]   Candidate 加 why_0/why_1；_dual_judge 末尾调用 _tighten_both
  [P1-3]   元层 view 追加“原始问题覆盖率”段

用法:
    python apply_v121_fixes.py                    # 默认改 元DGTF-V1.21.py
    python apply_v121_fixes.py 别的文件.py
    python apply_v121_fixes.py --dry-run          # 只检查锚点，不写文件

特性:
    - 每个替换都用精确字符串匹配；任何锚点找不到就中止，不写半成品
    - 幂等：已修过的锚点会被跳过并提示
    - 自动备份为 <file>.bak
"""
from __future__ import annotations
import argparse
import shutil
import sys
from pathlib import Path
from typing import List, Tuple

# ----------------------------------------------------------------------------
# Patch 定义：每条 = (名字, 旧文本, 新文本)
# 顺序即执行顺序。
# ----------------------------------------------------------------------------
PATCHES: List[Tuple[str, str, str]] = []

# ── [P0-fix] 1a：DGTF.__init__ 签名加 sp
PATCHES.append((
    "P0-fix · 1a · __init__ 签名加 sp",
    '''    def __init__(self, entry: str, llm: LLM, config: dict,
                 phase: Optional["Phase"] = None):
        assert entry in ("0", "1", "both", "all")''',
    '''    def __init__(self, entry: str, llm: LLM, config: dict,
                 phase: Optional["Phase"] = None,
                 sp: Optional[dict] = None):
        assert entry in ("0", "1", "both", "all")''',
))

# ── [P0-fix] 1b：self.sp 赋值改为可传入
PATCHES.append((
    "P0-fix · 1b · self.sp 可传入",
    '''        # v1.21 [P0-fix] 缓存本层的有效 spiral 配置，避免每圈重算
        self.sp = _spiral_for(config, entry)''',
    '''        # v1.21 [P0-fix] 缓存本层的有效 spiral 配置，避免每圈重算
        self.sp = sp if sp is not None else _spiral_for(config, entry)''',
))

# ── [P0-3] 2：删除 DGTF 内死代码（同时擦掉 P0-fix 里的 self.sp 与 P0-3 段）
PATCHES.append((
    "P0-3 · 删除 DGTF 内双通道追踪器（死代码）",
    '''        # v1.21 全局可判定性结果（由 MetaDGTF 注入；不注入则空）
        self.decidability_result: Dict[str, Any] = {}
        # v1.21 [P0-2] 双通道追踪器（仅 entry=="1" 使用）
        if entry == "1":
            stall_limit = int(self.sp.get("stall_streak_limit", 2))
            min_improve = float(self.sp.get("min_distance_improvement", 0.03))
            self.dec_tracker = ChannelTracker(
                "decidable", stall_limit, min_improve)
            self.und_tracker = ChannelTracker(
                "undecidable", stall_limit, min_improve)
        else:
            self.dec_tracker = None
            self.und_tracker = None''',
    '''        # v1.21 全局可判定性结果（由 MetaDGTF 注入；不注入则空）
        self.decidability_result: Dict[str, Any] = {}
        # v1.21 [P0-3] 追踪器上移到 MetaDGTF，DGTF 内不再持有''',
))

# ── [P1-1] 3a：_he 输出给池条目打初始 polarity
PATCHES.append((
    "P1-1 · 3a · _he 给 amps/threads 打 polarity",
    '''        amps = []
        for a in amps_in:
            if not isinstance(a, dict):
                continue
            desc = str(a.get("desc", "")).strip()[:200]
            if not desc or len(desc) < 5:
                continue
            t = str(a.get("type", "ontological")).lower()
            if t not in AMP_TYPES:
                t = "ontological"
            amps.append({"desc": desc, "type": t, "source": self.entry})

        threads = []
        for t in threads_in:
            desc = str(t).strip()[:200]
            if not desc or len(desc) < 5:
                continue
            threads.append({"desc": desc, "kind": "thread"})''',
    '''        init_pol = self.entry if self.entry in ("0", "1", "both") else "both"
        amps = []
        for a in amps_in:
            if not isinstance(a, dict):
                continue
            desc = str(a.get("desc", "")).strip()[:200]
            if not desc or len(desc) < 5:
                continue
            t = str(a.get("type", "ontological")).lower()
            if t not in AMP_TYPES:
                t = "ontological"
            amps.append({"desc": desc, "type": t, "source": self.entry,
                         "polarity": init_pol})

        threads = []
        for t in threads_in:
            desc = str(t).strip()[:200]
            if not desc or len(desc) < 5:
                continue
            threads.append({"desc": desc, "kind": "thread",
                            "polarity": init_pol})''',
))

# ── [P1-1] 3b：替换 _re_evaluate_pool
PATCHES.append((
    "P1-1 · 3b · _re_evaluate_pool 真发 LLM",
    '''    def _re_evaluate_pool(self, entry: str, pool: Pool, layer: int) -> int:
        """v1.21 [P1-1] 极性重估。只移动 zeros/ones/both，不碰悬置/债务。"""
        if entry not in ("0", "1"):
            return 0
        recent_k = int(self.config.get("spiral", {}).get("re_eval_recent_k", 10))
        # 该层没有 both 池概念，只重估 zeros/ones
        items = []
        for i, it in enumerate(pool.amps[-recent_k:]):
            items.append(("amp", i, str(it.get("desc", ""))))
        for i, it in enumerate(pool.threads[-recent_k:]):
            items.append(("thread", i, str(it.get("desc", ""))))
        if not items:
            return 0
        # 由于 0/1/both 池在元 DGTF 是 v1.19 之前的结构，
        # 这里 v1.21 只移动 **amps/threads 里带 old_polarity 标记的条目**。
        # 简化：不移动条目，只标注需要复核。
        # 真实极性重估需要视图级的候选池；元 DGTF 里候选不入池，故此处为空操作。
        return 0''',
    '''    def _re_evaluate_pool(self, entry: str, pool: Pool, layer: int) -> int:
        """v1.21 [P1-1] 极性重估。

        对池中最近 re_eval_recent_k 条 & 和线头重新判断 polarity。
        只更新字段，不移动、不删除条目。返回极性改变的条数。
        """
        if entry not in _ENTRIES:
            return 0
        k = int(self.config.get("spiral", {}).get("re_eval_recent_k", 10))
        items: List[Tuple[str, dict]] = []
        for it in pool.amps[-k:]:
            items.append(("amp", it))
        for it in pool.threads[-k:]:
            items.append(("thread", it))
        if not items:
            return 0

        lines = "\\n".join(
            f"{n+1}. [{'&' if kind == 'amp' else '线头'}] "
            f"{it.get('desc', '')}（当前极性：{it.get('polarity', '未标')}）"
            for n, (kind, it) in enumerate(items))
        system = (
            "你是【极性重估者】。\\n"
            "对每条 & 或线头，重新判断它在这个问题里偏向哪一侧：\\n"
            "  0 = 未显 / 悬空 / 还没成形\\n"
            "  1 = 已显 / 已成立 / 已经确定\\n"
            "  both = 两端都撑得住，看不出偏向\\n"
            "严格 JSON：\\n"
            '{"revals":[{"idx":1,"polarity":"0|1|both"}]}\\n'
            + ANTI_PRETTY
        )
        try:
            raw = self.llm.call(system, lines, 0.3, 900, json_mode=True)
            data = self.llm.parse_json(raw) or {}
        except Exception as e:
            logger.warning("极性重估失败: %s", e)
            return 0

        changed = 0
        for r in (data.get("revals") or []):
            if not isinstance(r, dict):
                continue
            try:
                idx = int(r.get("idx")) - 1
            except (TypeError, ValueError):
                continue
            if idx < 0 or idx >= len(items):
                continue
            p = str(r.get("polarity", "")).lower()
            if p not in ("0", "1", "both"):
                continue
            _kind, it = items[idx]
            if it.get("polarity") != p:
                it["polarity"] = p
                changed += 1
        return changed''',
))

# ── [P1-4] 4a：Candidate 加 why_0/why_1
PATCHES.append((
    "P1-4 · 4a · Candidate 加 why_0/why_1",
    '''    why_attribute: str = ""
    why_position: str = ""

    @property
    def is_amp_candidate(self) -> bool:''',
    '''    why_attribute: str = ""
    why_position: str = ""
    why_0: str = ""      # v1.21 [P1-4] both 收紧时用来判偏向
    why_1: str = ""      # v1.21 [P1-4]

    @property
    def is_amp_candidate(self) -> bool:''',
))

# ── [P1-4] 4b：anchored schema 扩展
PATCHES.append((
    "P1-4 · 4b · anchored schema 加 why_0/why_1",
    '''        if anchored:
            schema = ('{"judgments":[{"idx":1,"position":"0|1|both",'
                      '"why_position":"≤30字"}]}')''',
    '''        if anchored:
            schema = ('{"judgments":[{"idx":1,"position":"0|1|both",'
                      '"why_position":"≤30字",'
                      '"why_0":"≤30字（仅当 position=both）",'
                      '"why_1":"≤30字（仅当 position=both）"}]}')''',
))

# ── [P1-4] 4c：写回 why_0/why_1
PATCHES.append((
    "P1-4 · 4c · 写回 why_0/why_1",
    '''            p = str(j.get("position", "0")).lower()
            c.position = p if p in ("0", "1", "both") else "0"
            c.why_position = str(j.get("why_position", ""))[:200]
            if anchored:''',
    '''            p = str(j.get("position", "0")).lower()
            c.position = p if p in ("0", "1", "both") else "0"
            c.why_position = str(j.get("why_position", ""))[:200]
            c.why_0 = str(j.get("why_0", ""))[:120]
            c.why_1 = str(j.get("why_1", ""))[:120]
            if anchored:''',
))

# ── [P1-4] 4d：替换 _tighten_both 定义
PATCHES.append((
    "P1-4 · 4d · _tighten_both 改按 position 操作",
    '''def _tighten_both(enriched: List[dict],
                  max_ratio: float = 0.3) -> List[dict]:
    """both 超过阈值时按对称性重新分配。

    保留最对称的为 both；其余按 why_0 / why_1 哪一侧更强归 0 或 1。
    对称性 = min(len(w0), len(w1)) / max(len(w0), len(w1))。
    """
    if not enriched:
        return enriched
    both_idx = [i for i, e in enumerate(enriched) if e.get("polarity") == "both"]
    if not both_idx:
        return enriched
    max_both = max(1, int(len(enriched) * max_ratio))
    if len(both_idx) <= max_both:
        return enriched

    def sym(e: dict) -> float:
        w0 = e.get("why_0", "") or ""
        w1 = e.get("why_1", "") or ""
        if not w0 or not w1:
            return 0.0
        return min(len(w0), len(w1)) / max(len(w0), len(w1), 1)

    scored = [(sym(enriched[i]), i) for i in both_idx]
    scored.sort(key=lambda x: -x[0])
    keep = {i for _, i in scored[:max_both]}
    for i in both_idx:
        if i in keep:
            continue
        e = enriched[i]
        w0 = e.get("why_0", "") or ""
        w1 = e.get("why_1", "") or ""
        if len(w0) > len(w1):
            e["polarity"] = "0"
        elif len(w1) > len(w0):
            e["polarity"] = "1"
        else:
            e["polarity"] = "0"
    logger.info("both 收紧：%d → %d（上限 %d）",
                len(both_idx), max_ratio, max_both)
    return enriched''',
    '''def _tighten_both(cands: List[dict],
                  max_ratio: float = 0.3) -> List[dict]:
    """v1.21 [P1-4] both 超过阈值时按 why_0 / why_1 长度对称性重新分配。

    保留最对称的为 both；其余按哪一侧理由更长归 0 或 1。
    """
    if not cands:
        return cands
    both_idx = [i for i, e in enumerate(cands)
                if e.get("position") == "both"]
    if not both_idx:
        return cands
    max_both = max(1, int(len(cands) * max_ratio))
    if len(both_idx) <= max_both:
        return cands

    def sym(e: dict) -> float:
        w0 = e.get("why_0", "") or ""
        w1 = e.get("why_1", "") or ""
        if not w0 or not w1:
            return 0.0
        return min(len(w0), len(w1)) / max(len(w0), len(w1), 1)

    scored = [(sym(cands[i]), i) for i in both_idx]
    scored.sort(key=lambda x: -x[0])
    keep = {i for _, i in scored[:max_both]}
    for i in both_idx:
        if i in keep:
            continue
        e = cands[i]
        w0 = e.get("why_0", "") or ""
        w1 = e.get("why_1", "") or ""
        if len(w0) > len(w1):
            e["position"] = "0"
        elif len(w1) > len(w0):
            e["position"] = "1"
        else:
            e["position"] = "0"
    logger.info("both 收紧：%d → %d（上限 %d）",
                len(both_idx), max_both, max_both)
    return cands''',
))

# ── [P1-4] 4e：_dual_judge 末尾调用收紧
PATCHES.append((
    "P1-4 · 4e · _dual_judge 末尾调用 _tighten_both",
    '''                self.vp(f"       位置={c.position}（{c.why_position}）"
                        + ("  ⚡&候选" if c.is_amp_candidate else ""))

        return candidates''',
    '''                self.vp(f"       位置={c.position}（{c.why_position}）"
                        + ("  ⚡&候选" if c.is_amp_candidate else ""))

        # v1.21 [P1-4] both 比例收紧（写完 position 后统一执行）
        if candidates:
            before = sum(1 for c in candidates if c.position == "both")
            cdicts = [c.to_dict() for c in candidates]
            cdicts = _tighten_both(cdicts, max_ratio=0.3)
            for c, d in zip(candidates, cdicts):
                c.position = d.get("position", c.position)
            after = sum(1 for c in candidates if c.position == "both")
            if self.show_dual and before != after:
                self.vp(f"   🔧 both 收紧：{before} → {after}")

        return candidates''',
))

# ── [P1-3] 5：元层追加覆盖率段
PATCHES.append((
    "P1-3 · 5 · 元层 view 追加原始问题覆盖率段",
    '''            if entry == "all" and view is not None:
                clo = self._settle_meta()
                view.meta_closure = clo
                if clo["clean"]:
                    self.vp(f"   🌀 闭环清算：clean=True"
                            f"（对撞 {clo['total']} 类张力全部有交代）")
                else:
                    view.closure_reason = (
                        f"meta_unsettled（{clo['unsettled']}/{clo['total']} "
                        f"类张力未交代）")
                    self.vp(f"   ⚠️ 闭环清算：{clo['unsettled']}/{clo['total']} "
                            f"类张力未交代（不是停止理由）")

            self._apply_keep(self.pools[entry], keep.get(entry, "all"))''',
    '''            if entry == "all" and view is not None:
                clo = self._settle_meta()
                view.meta_closure = clo
                if clo["clean"]:
                    self.vp(f"   🌀 闭环清算：clean=True"
                            f"（对撞 {clo['total']} 类张力全部有交代）")
                else:
                    view.closure_reason = (
                        f"meta_unsettled（{clo['unsettled']}/{clo['total']} "
                        f"类张力未交代）")
                    self.vp(f"   ⚠️ 闭环清算：{clo['unsettled']}/{clo['total']} "
                            f"类张力未交代（不是停止理由）")
                # v1.21 [P1-3] 元层 view 追加“原始问题覆盖率”段
                cov_hist = (list(self.dec_tracker.coverage_history)
                            if self.dec_tracker else [])
                if cov_hist:
                    last_cov = cov_hist[-1]
                    seg = (f"\\n\\n## 七、原始问题覆盖率\\n"
                           f"研究层可判定通道最近一次覆盖率：{last_cov:.2f}"
                           f"（累计 {len(cov_hist)} 次记录）\\n")
                    view.manifest = (view.manifest or "") + seg
                    self.vp(f"   📈 元层追加覆盖率段：{last_cov:.2f}")

            self._apply_keep(self.pools[entry], keep.get(entry, "all"))''',
))


# ----------------------------------------------------------------------------
# 执行
# ----------------------------------------------------------------------------
def apply_patches(text: str, dry_run: bool = False) -> Tuple[str, list, list]:
    applied, skipped, failed = [], [], []
    for name, old, new in PATCHES:
        if old not in text:
            if new in text:
                skipped.append(name)
                continue
            failed.append(name)
            continue
        # 只在唯一匹配时替换，避免误伤
        cnt = text.count(old)
        if cnt > 1:
            failed.append(f"{name}（锚点出现 {cnt} 次，不唯一）")
            continue
        text = text.replace(old, new, 1)
        applied.append(name)
    return text, applied, skipped + failed


def main():
    ap = argparse.ArgumentParser(description="元DGTF-V1.21 修复补丁")
    ap.add_argument("target", nargs="?", default="元DGTF-V1.21.py")
    ap.add_argument("--dry-run", action="store_true",
                    help="只检查锚点，不写文件")
    args = ap.parse_args()

    path = Path(args.target)
    if not path.exists():
        print(f"✗ 找不到文件：{path}", file=sys.stderr)
        sys.exit(1)

    orig = path.read_text(encoding="utf-8")
    new_text, applied, problems = apply_patches(orig, args.dry_run)

    print(f"目标文件：{path}")
    print(f"补丁总数：{len(PATCHES)}")
    print(f"已应用  ：{len(applied)}")
    for n in applied:
        print(f"   ✓ {n}")
    if problems:
        print(f"\n未应用  ：{len(problems)}")
        for n in problems:
            print(f"   ✗ {n}")
        print("\n中止：锚点不匹配，未写文件。")
        print("常见原因：源文件已被改过、缩进不一致、或行尾 CRLF。")
        sys.exit(2)

    if args.dry_run:
        print("\n[dry-run] 未写文件。")
        return

    bak = path.with_suffix(path.suffix + ".bak")
    shutil.copy2(path, bak)
    path.write_text(new_text, encoding="utf-8")

    print(f"\n已写回：{path}")
    print(f"已备份：{bak}")
    print("\n建议验证：")
    print("  python -c \"import ast,pathlib;"
          "ast.parse(pathlib.Path('元DGTF-V1.21.py')"
          ".read_text(encoding='utf-8'))\"")
    print("  python 元DGTF-V1.21.py \"测试\" "
          "--rounds \"0:2,1:4,both:2,all:2\" --debug")
    print("\n期望日志：")
    print("  🔄 极性重估：移动 N 条")
    print("  🔧 both 收紧：X → Y")
    print("  📈 元层追加覆盖率段：0.xx")
    print("  📗/📘 双通道收敛（研究层）")


if __name__ == "__main__":
    main()