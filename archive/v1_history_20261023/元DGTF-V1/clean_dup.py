#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清理 元DGTF 里重复的交互函数整组。

两组 _ask_question/_ask_config/_parse_channels/_ask_continue/_interactive_run
从 5415 起和 5541 起各一份。删除前一份，保留后一份（与运行语义一致）。
"""
import re
import sys
from pathlib import Path


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    path = Path(args.target)
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")

    # 找所有顶层 def _ask_question():
    aq = [i for i, l in enumerate(lines)
          if re.match(r"^def\s+_ask_question\s*\(", l)]
    print(f"def _ask_question() 数量：{len(aq)}，行号：{[i+1 for i in aq]}")
    if len(aq) < 2:
        print("只有一份，无需清理。")
        return

    i1, i2 = aq[0], aq[1]
    group_size = i2 - i1
    print(f"组间距（重复区长度）：{group_size} 行")

    # 从 i1 往上收注释头，找最近的 # ==== 行
    start1 = i1
    while start1 > 0:
        prev = lines[start1 - 1]
        if prev.startswith("# ==="):
            start1 -= 1
            break
        if prev.startswith("#") or prev.strip() == "":
            start1 -= 1
            continue
        break

    # 第二组起点
    start2 = start1 + group_size

    # 第二组结束 = 下一处顶层 def main
    end2 = next(
        (i for i in range(start2, len(lines))
         if lines[i].startswith("def main():")),
        len(lines))

    print(f"\n第一组范围：行 {start1 + 1} 到 {start2}（共 {start2 - start1} 行）")
    print(f"  头行：{lines[start1][:80]}")
    print(f"  尾行：{lines[start2 - 1][:80]}")
    print(f"\n第二组范围：行 {start2 + 1} 到 {end2}（共 {end2 - start2} 行）")
    print(f"  头行：{lines[start2][:80]}")
    print(f"  尾行：{lines[end2 - 1][:80]}")

    # 快速对比两组长度相同
    if end2 - start2 != group_size:
        print(f"\n⚠️ 第二组长度 {end2 - start2} 与组间距 {group_size} 不同，"
              "删前请人工核对。")
    else:
        print(f"\n两组长度一致（{group_size} 行），结构对齐。")

    if args.dry_run:
        print("\n[dry-run] 未写文件。")
        return

    # 删除第一组
    del lines[start1:start2]
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n已删除第一组（原行 {start1 + 1} 到 {start2}），已写回：{path}")


if __name__ == "__main__":
    main()