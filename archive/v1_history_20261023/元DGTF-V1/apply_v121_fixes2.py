#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes2.py

修复 coverage_of 单通道退化：

  问题：当研究层子问题全为 undecidable 时，coverage_of 返回 1.0，
        导致 dec_tracker 立刻 mark_converged，与 und_tracker 一起
        触发“双通道均收敛”，研究层 1 圈即停。

  修法：
    A. coverage_of 返回 Optional[float]；无 decidable 子问题 → None
    B. run_layer 里 cov is None 时不更新 dec_tracker、不 mark_converged
    C. save_result 里 settlement.coverage 兼容 None
    D. P1-3 元层覆盖率段：无 decidable 时 fallback 到 undecidable clarity

用法:
    python apply_v121_fixes2.py                 # 默认改 元DGTF-V1.21.py
    python apply_v121_fixes2.py --dry-run
    python apply_v121_fixes2.py 别的文件.py
"""
from __future__ import annotations
import argparse
import shutil
import sys
from pathlib import Path
from typing import List, Tuple

PATCHES: List[Tuple[str, str, str]] = []

# ── A. coverage_of 返回 None
PATCHES.append((
    "A · coverage_of 无 decidable 子问题时返回 None",
    '''def coverage_of(pool, cfg: dict) -> float:
    subs = [s for s in pool.sub_questions
            if s.get("decidability") == "decidable"]
    if not subs:
        return 1.0
    tot = sum(float(s.get("weight", 1.0)) for s in subs)
    if tot <= 0:
        return 1.0''',
    '''def coverage_of(pool, cfg: dict) -> Optional[float]:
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
        return None''',
))

# ── B. run_layer 里 cov is None 分支
PATCHES.append((
    "B · run_layer 区分 cov is None",
    '''                if entry == "1":
                    st = update_deferrals(
                        self.pools[entry], view, layer_no, sp)
                    if any(st[k] for k in ("new", "handled", "escalated",
                                           "answered")):
                        self.vp(f"   ⏳ 债务：新增{st['new']} 确认{st['confirmed']} "
                                f"清偿{st['handled']} 升级{st['escalated']} "
                                f"回答{st['answered']}")
                    cov = coverage_of(self.pools[entry], sp)
                    self.vp(f"   📊 可判定覆盖率 {cov:.0%}")
                    # v1.21 [P0-3] 双通道追踪器更新
                    if self.dec_tracker is not None and self.und_tracker is not None:
                        answered = sum(
                            1 for s in self.pools["1"].sub_questions
                            if s.get("decidability") == "decidable"
                            and s.get("status") == "answered")
                        self.dec_tracker.update_decidable(cov, answered)
                        if view.undecidable_product:
                            und_clarity = float(
                                view.undecidable_product.get("clarity", 0.0) or 0.0)
                            und_amps = list(
                                view.undecidable_product.get("structural_amps") or [])
                        else:
                            und_clarity = 0.0
                            und_amps = []
                        self.und_tracker.update_undecidable(und_amps, und_clarity)
                        if cov >= 0.7 and not self.dec_tracker.converged:
                            self.dec_tracker.mark_converged(layer_no)
                            self.vp(f"   📗 可判定通道收敛（第 {layer_no} 圈）")
                        if (len(und_amps) >= 2 and und_clarity >= 0.6
                                and not self.und_tracker.converged):
                            self.und_tracker.mark_converged(layer_no)
                            self.vp(f"   📘 不可判定通道收敛（第 {layer_no} 圈）")''',
    '''                if entry == "1":
                    st = update_deferrals(
                        self.pools[entry], view, layer_no, sp)
                    if any(st[k] for k in ("new", "handled", "escalated",
                                           "answered")):
                        self.vp(f"   ⏳ 债务：新增{st['new']} 确认{st['confirmed']} "
                                f"清偿{st['handled']} 升级{st['escalated']} "
                                f"回答{st['answered']}")
                    cov = coverage_of(self.pools[entry], sp)
                    if cov is not None:
                        self.vp(f"   📊 可判定覆盖率 {cov:.0%}")
                    else:
                        self.vp("   📊 可判定覆盖率 N/A"
                                "（无 decidable 子问题，可判定通道不适用）")
                    # v1.21 [P0-3] 双通道追踪器更新
                    if self.dec_tracker is not None and self.und_tracker is not None:
                        # 可判定通道：只在 cov 有效时更新（None 表示通道不存在）
                        if cov is not None:
                            answered = sum(
                                1 for s in self.pools["1"].sub_questions
                                if s.get("decidability") == "decidable"
                                and s.get("status") == "answered")
                            self.dec_tracker.update_decidable(cov, answered)
                            if cov >= 0.7 and not self.dec_tracker.converged:
                                self.dec_tracker.mark_converged(layer_no)
                                self.vp(f"   📗 可判定通道收敛（第 {layer_no} 圈）")
                        # 不可判定通道：独立追踪，不受 cov 影响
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
))

# ── C. save_result 里 settlement.coverage 兼容 None
PATCHES.append((
    "C · save_result 里 settlement.coverage 兼容 None",
    '''            if v.get("settlement"):
                stl = v["settlement"]
                f.write(f"\\n**终局清算**：clean={stl.get('clean')}，"
                        f"遗留 {stl.get('leftover', 0)} 项，"
                        f"可判定覆盖率 {stl.get('coverage', 0):.0%}\\n")''',
    '''            if v.get("settlement"):
                stl = v["settlement"]
                _cov = stl.get("coverage")
                _cov_s = f"{_cov:.0%}" if isinstance(_cov, (int, float)) else "N/A"
                f.write(f"\\n**终局清算**：clean={stl.get('clean')}，"
                        f"遗留 {stl.get('leftover', 0)} 项，"
                        f"可判定覆盖率 {_cov_s}\\n")''',
))

# ── D. P1-3 元层覆盖率段 fallback 到 undecidable clarity
PATCHES.append((
    "D · P1-3 覆盖率段 fallback 到 undecidable clarity",
    '''                # v1.21 [P1-3] 元层 view 追加“原始问题覆盖率”段
                cov_hist = (list(self.dec_tracker.coverage_history)
                            if self.dec_tracker else [])
                if cov_hist:
                    last_cov = cov_hist[-1]
                    seg = (f"\\n\\n## 七、原始问题覆盖率\\n"
                           f"研究层可判定通道最近一次覆盖率：{last_cov:.2f}"
                           f"（累计 {len(cov_hist)} 次记录）\\n")
                    view.manifest = (view.manifest or "") + seg
                    self.vp(f"   📈 元层追加覆盖率段：{last_cov:.2f}")''',
    '''                # v1.21 [P1-3] 元层 view 追加“原始问题覆盖率”段
                cov_hist = (list(self.dec_tracker.coverage_history)
                            if self.dec_tracker else [])
                und_hist = (list(self.und_tracker.und_clarity_history)
                            if self.und_tracker else [])
                if cov_hist:
                    last_cov = cov_hist[-1]
                    seg = (f"\\n\\n## 七、原始问题覆盖率\\n"
                           f"研究层可判定通道最近一次覆盖率：{last_cov:.2f}"
                           f"（累计 {len(cov_hist)} 次记录）\\n")
                    view.manifest = (view.manifest or "") + seg
                    self.vp(f"   📈 元层追加覆盖率段：{last_cov:.2f}")
                elif und_hist:
                    last_cl = und_hist[-1]
                    seg = (f"\\n\\n## 七、原始问题覆盖率\\n"
                           f"无 decidable 子问题（可判定通道不适用）。\\n"
                           f"不可判定通道最近一次清晰度：{last_cl:.2f}"
                           f"（累计 {len(und_hist)} 次记录）\\n")
                    view.manifest = (view.manifest or "") + seg
                    self.vp(f"   📈 元层追加覆盖率段"
                            f"（fallback 到 und clarity）：{last_cl:.2f}")''',
))


def apply_patches(text: str) -> Tuple[str, list, list]:
    applied, skipped, failed = [], [], []
    for name, old, new in PATCHES:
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


def main():
    ap = argparse.ArgumentParser(description="coverage_of 单通道退化修复")
    ap.add_argument("target", nargs="?", default="元DGTF-V1.21.py")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    path = Path(args.target)
    if not path.exists():
        print(f"✗ 找不到文件：{path}", file=sys.stderr)
        sys.exit(1)

    orig = path.read_text(encoding="utf-8")
    new_text, applied, problems = apply_patches(orig)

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
        sys.exit(2)

    if args.dry_run:
        print("\n[dry-run] 未写文件。")
        return

    bak = path.with_suffix(path.suffix + ".bak2")
    shutil.copy2(path, bak)
    path.write_text(new_text, encoding="utf-8")
    print(f"\n已写回：{path}")
    print(f"已备份：{bak}")

    print("\n建议重跑（同题同圈数）：")
    print('  python 元DGTF-V1.21.py "我们所处的世界是真实的吗？" '
          '--rounds "0:2,1:4,both:2,all:2"')
    print("\n期望新日志：")
    print("  📊 可判定覆盖率 N/A（无 decidable 子问题，可判定通道不适用）")
    print("  📘 不可判定通道收敛（第 N 圈）      ← 只有这一条")
    print("  ⏹ 螺旋停止：...（研究层再跑多圈后才停，不是 1 圈）")
    print("  📈 元层追加覆盖率段（fallback 到 und clarity）：0.xx")


if __name__ == "__main__":
    main()