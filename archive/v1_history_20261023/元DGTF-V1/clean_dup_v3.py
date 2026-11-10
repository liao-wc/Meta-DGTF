#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清理 v1.21.9 里 fixes9e 的交互函数残留。

三块：
  1. 第一组交互函数（# ===/v1.21.7 [fixes9e]/# === 到下一个 # ===）
  2. main 里的 if args.interactive: 分支
  3. argparse 里的 -i/--interactive 定义
"""
import re
import sys
from pathlib import Path


def find_comment_block_start(lines, marker):
    """找包含 marker 的注释块的起点（# === 行）。"""
    for i, l in enumerate(lines):
        if marker in l:
            j = i
            while j > 0 and lines[j - 1].lstrip().startswith("#"):
                j -= 1
            return j
    return -1


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    path = Path(args.target)
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")

    # 1. 找 fixes9e 注释块起点
    s9e = find_comment_block_start(lines, "v1.21.7 [fixes9e]")
    if s9e < 0:
        print("✗ 找不到 fixes9e 注释块")
        sys.exit(1)
    # 2. 找 fixes9f 注释块起点
    s9f = find_comment_block_start(lines, "v1.21.7 [fixes9f]")
    if s9f < 0 or s9f <= s9e:
        print("✗ 找不到 fixes9f 注释块，或次序不对")
        sys.exit(1)

    print(f"fixes9e 块起点（1-based）：{s9e + 1}")
    print(f"  首行：{lines[s9e]}")
    print(f"fixes9f 块起点（1-based）：{s9f + 1}")
    print(f"  首行：{lines[s9f]}")
    print(f"将删除：{s9f - s9e} 行（fixes9e 整组）")

    # 3. 找 main 里 if args.interactive 分支（以 "if args.interactive" 开头的那 4 行）
    main_start = next((i for i, l in enumerate(lines)
                       if l.startswith("def main():")), -1)
    if main_start < 0:
        print("✗ 找不到 def main")
        sys.exit(1)

    inter_branch = []
    for i in range(main_start, len(lines)):
          if lines[i].strip() == "if args.interactive:":
            # 连同上方注释和下方 return 一起删
            j0 = i
            # 上方紧邻的注释
            while j0 > 0 and lines[j0 - 1].lstrip().startswith("#"):
                j0 -= 1
            # 下方连续的 return / blank
            j1 = i + 1
            while j1 < len(lines) and (
                    lines[j1].strip() == "" or
                    lines[j1].lstrip().startswith("return") or
                    lines[j1].lstrip().startswith("_interactive_run")):
                j1 += 1
            inter_branch.append((j0, j1))
    if inter_branch:
        print(f"\n找到 {len(inter_branch)} 处 if args.interactive 分支：")
        for j0, j1 in inter_branch:
            print(f"  行 {j0 + 1} 到 {j1}（共 {j1 - j0} 行）")
            for k in range(j0, j1):
                print(f"    {lines[k]}")

    # 4. 找 argparse 里的 -i/--interactive
    arg_line = None
    for i, l in enumerate(lines):
        if '"-i"' in l or "'-i'" in l or '"--interactive"' in l:
            arg_line = i
            break
    if arg_line is not None:
        # 找完整 add_argument 语句（可能多行）
        j = arg_line
        # 往前，找包含 add_argument 的起始行
        start_a = j
        while start_a > 0 and "add_argument" not in lines[start_a]:
            start_a -= 1
        # 往后，找到匹配的右括号
        end_a = start_a
        depth = 0
        while end_a < len(lines):
            depth += lines[end_a].count("(") - lines[end_a].count(")")
            if end_a > start_a and depth <= 0 and ")" in lines[end_a]:
                break
            end_a += 1
        print(f"\nargparse -i/--interactive：行 {start_a + 1} 到 {end_a + 1}")
        for k in range(start_a, end_a + 1):
            print(f"    {lines[k]}")

    if args.dry_run:
        print("\n[dry-run] 未写文件。")
        return

    # 顺序：从后往前删，行号不乱
    deletions = []
    deletions.append((s9e, s9f))  # fixes9e 整组
    for j0, j1 in inter_branch:
        deletions.append((j0, j1))
    if arg_line is not None:
        deletions.append((start_a, end_a + 1))

    # 去重合并（按起点倒序）
    deletions = sorted(set(deletions), key=lambda x: -x[0])

    for j0, j1 in deletions:
        del lines[j0:j1]

    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n已清理并写回：{path}")


if __name__ == "__main__":
    main()