#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes3.py

修复 too_many_amp_candidates 的层间误报：

  问题：0/1 层的锚点通常比原始问题更收敛（如"世界是否真实"收缩成
        "判定标准由什么充当"），阳展开必然产出大量"相关但锚点未提"
        的候选，&候选比例天然偏高（60%+）。50% 的阈值对 0/1 层不适用，
        每次运行都误报"疑似判断机械全反"。

  修法：
    Q1. _quality_check：阈值按层区分（0/1 层 0.75，both/all 层 0.5）
    Q2. _quality_verdict：单独触发时用描述性措辞，不再喊"全反"；
        与 position_all_same 同时出现时保持原有严重警告。

  不改动 is_amp_candidate 的定义，不改判定逻辑本身，只改质量线索的
  触发阈值与措辞。

用法:
    python apply_v121_fixes3.py                     # 默认改 元DGTF-V1.21.py
    python apply_v121_fixes3.py --dry-run
    python apply_v121_fixes3.py 别的文件.py
"""
from __future__ import annotations
import argparse
import shutil
import sys
from pathlib import Path
from typing import List, Tuple

PATCHES: List[Tuple[str, str, str]] = []

# ── Q1 · _quality_check 阈值分层
PATCHES.append((
    "Q1 · too_many_amp_candidates 按层区分阈值",
    '''        if view.candidates:
            ratio = len(amp_cands) / len(view.candidates)
            if ratio > 0.5:
                flags.append(f"too_many_amp_candidates({ratio:.0%})")''',
    '''        if view.candidates:
            ratio = len(amp_cands) / len(view.candidates)
            # 0/1 层：锚点收敛，阳展开必然产出大量「相关但锚点未提」的
            #         候选，&候选比例天然偏高，阈值放宽到 0.75
            # both/all 层：保持 0.5
            thr = 0.75 if self.entry in ("0", "1") else 0.5
            if ratio > thr:
                flags.append(f"too_many_amp_candidates({ratio:.0%})")''',
))

# ── Q2 · _quality_verdict 措辞分层
# 只替换「单独触发」那一支。与 collapse（position_all_same）同时触发的
# 严重警告分支保持原样，因为那才是真正的机械全反。
PATCHES.append((
    "Q2 · too_many_amp_candidates 措辞分层",
    '''        if has("too_many_amp_candidates"):
            return "& 候选占比过高，疑似判断机械全反"''',
    '''        if has("too_many_amp_candidates"):
            return ("& 候选占比偏高（0/1 层锚点收敛时为正常现象；"
                    "both/all 层超过 0.5 需留意）")''',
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
    ap = argparse.ArgumentParser(description="too_many_amp_candidates 层间误报修复")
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
        print("常见原因：源文件已被改过、缩进不一致、或行尾 CRLF。")
        sys.exit(2)

    if args.dry_run:
        print("\n[dry-run] 未写文件。")
        return

    bak = path.with_suffix(path.suffix + ".bak3")
    shutil.copy2(path, bak)
    path.write_text(new_text, encoding="utf-8")

    print(f"\n已写回：{path}")
    print(f"已备份：{bak}")

    print("\n建议验证（同题、同圈数、同环境变量，对照上一轮）：")
    print('  python 元DGTF-V1.21.py "我们所处的世界是真实的吗？" '
          '--rounds "0:2,1:3,both:2,all:2" '
          '2>&1 | Tee-Object -FilePath run_fix3.log')
    print("\n期望变化：")
    print("  · 修行层 / 研究层不再出现 too_many_amp_candidates(60%+)")
    print("  · 即使出现，措辞是「偏高（0/1 层锚点收敛时为正常现象）」")
    print("    不再是「疑似判断机械全反」")
    print("  · 对撞层若仍是 69%，保留 too_many_amp_candidates，措辞也变")
    print("    （这是 both 层阈值 0.5 仍被触发，属于预期）")
    print("  · 若某层同时出现 position_all_same + too_many_amp_candidates,")
    print("    仍报「对偶判断塌缩（机械全反）」，这是真正的塌缩，保留原警告")


if __name__ == "__main__":
    main()