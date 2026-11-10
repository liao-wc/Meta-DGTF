#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes4.py

修复 is_amp_candidate 把 position="both" 误算为错位：

  问题：Candidate.is_amp_candidate 用
        `attribute != position` 判定 &候选。
        position="both" 时，attribute != "both" 恒为真，
        所有 both 候选都被算作 &候选。

        对撞层的 both 语义是"视条件"（PHASE_DUEL.dual_spec），
        它是第三态，不是错位。历史上曾导致对撞层
        too_many_amp_candidates(88%)。

  修法：is_amp_candidate 提前排除 position="both"。
        真错位（attribute=0 & position=1，或反之）保持入 &候选。

  影响：_dual_judge 的 amp_cands、_he 的 amp_hint、
        view.amps 入池的 &印记、_quality_check 的计数
        会同步减少。不改变判定逻辑本身。

用法:
    python apply_v121_fixes4.py                     # 默认改 元DGTF-V1.21.py
    python apply_v121_fixes4.py --dry-run
    python apply_v121_fixes4.py 别的文件.py
"""
from __future__ import annotations
import argparse
import shutil
import sys
from pathlib import Path
from typing import List, Tuple

PATCHES: List[Tuple[str, str, str]] = []

PATCHES.append((
    "R1 · is_amp_candidate 排除 position='both'",
    '''    @property
    def is_amp_candidate(self) -> bool:
        return (self.attribute != self.position
                or self.yin != self.yang)''',
    '''    @property
    def is_amp_candidate(self) -> bool:
        # position="both" 是第三态（看不出偏向 / 视条件），不是错位。
        # 排除它：否则对撞层 both 一多，&候选就爆炸（历史日志曾达 88%）。
        if self.position == "both":
            return False
        return (self.attribute != self.position
                or self.yin != self.yang)''',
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
    ap = argparse.ArgumentParser(description="is_amp_candidate both 误算修复")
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

    bak = path.with_suffix(path.suffix + ".bak4")
    shutil.copy2(path, bak)
    path.write_text(new_text, encoding="utf-8")

    print(f"\n已写回：{path}")
    print(f"已备份：{bak}")

    print("\n建议验证（同题、同圈数，对照上一轮）：")
    print('  python 元DGTF-V1.21.py "我们所处的世界是真的是吗？" '
          '--rounds "0:2,1:3,both:2,all:2" '
          '2>&1 | Tee-Object -FilePath run_fix4.log')
    print("\n期望变化：")
    print("  · 对撞层第 2 圈的 too_many_amp_candidates 从 69% 降到 ~31%，不再触发")
    print("  · 对撞层第 1 圈从 88% 降到 ~69%，仍触发但降幅明显")
    print("  · 0/1/元层不受影响（这些层 both 罕见，原本就不受此误算影响）")
    print("  · &印记（view.amps）数量减少——both 不再被当错位")


if __name__ == "__main__":
    main()