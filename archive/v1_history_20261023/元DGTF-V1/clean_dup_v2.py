#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清理 元DGTF 里重复的交互函数整组（v2：正确识别多行注释头）。

v1 只往上扫一行 # ===，漏了注释头前两行。v2 往上扫直到非注释非空行。
"""
import re
import sys
from pathlib import Path


def _comment_head_start(lines, def_idx):
    """从 def 行往上扫，返回注释头起点（0-based）。"""
    i = def_idx
    while i > 0:
        prev = lines[i - 1].rstrip()
        if prev == "" or prev.lstrip().startswith("#"):
            i -= 1
        else:
            break
    return i


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    path = Path(args.target)
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")

    aq = [i for i, l in enumerate(lines)
          if re.match(r"^def\s+_ask_question\s*\(", l)]
    print(f"def _ask_question() 数量：{len(aq)}，"
          f"行号：{[i + 1 for i in aq]}")
    if len(aq) < 2:
        print("只有一份，无需清理。")
        return

    i1, i2 = aq[0], aq[1]

    start1 = _comment_head_start(lines, i1)
    start2 = _comment_head_start(lines, i2)

    print(f"\n第一组：")
    print(f"  注释头起（0-based {start1}，1-based {start1 + 1}）")
    print(f"  注释头行 1：{lines[start1][:80]}")
    print(f"  注释头行 2：{lines[start1 + 1][:80]}")
    print(f"  注释头行 3：{lines[start1 + 2][:80]}")
    print(f"  def 行（1-based {i1 + 1}）：{lines[i1][:80]}")
    print(f"  本组行数：{start2 - start1}")

    print(f"\n第二组：")
    print(f"  注释头起（0-based {start2}，1-based {start2 + 1}）")
    print(f"  注释头行 1：{lines[start2][:80]}")
    print(f"  注释头行 2：{lines[start2 + 1][:80]}")
    print(f"  注释头行 3：{lines[start2 + 2][:80]}")
    print(f"  def 行（1-based {i2 + 1}）：{lines[i2][:80]}")

    # 找下一处 def main
    end = next(
        (i for i in range(start2, len(lines))
         if lines[i].startswith("def main():")),
        len(lines))
    print(f"\n第二组结束（def main 起）：0-based {end}，"
          f"1-based {end + 1}")
    print(f"第二组长度：{end - start2} 行")

    # 校验：删除 [start1, start2) 应正好是第一组
    deleted = lines[start1:start2]
    print(f"\n将删除：0-based [{start1}, {start2})，"
          f"共 {len(deleted)} 行")
    print(f"  删除区首行（1-based {start1 + 1}）："
          f"{deleted[0][:80]}")
    print(f"  删除区末行（1-based {start2}）："
          f"{deleted[-1][:80]}")

    # 校验：删除后剩下的应包含第二组完整
    remaining_head = lines[start2:start2 + 3]
    print(f"\n删除后新首行（1-based {start1 + 1}）：")
    for l in remaining_head:
        print(f"  {l[:80]}")

    if args.dry_run:
        print("\n[dry-run] 未写文件。")
        return

    del lines[start1:start2]
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n已删除并写回：{path}")


if __name__ == "__main__":
    main()