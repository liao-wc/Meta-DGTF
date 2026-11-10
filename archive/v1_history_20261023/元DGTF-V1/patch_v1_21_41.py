#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF v1.21.41 patch 脚本

从 v1.21.40 生成 v1.21.41。

本次改动（v1.21.40 全跑暴露问题修复）：
  [fix-72 v3] 覆盖 self-check 判定的复述：
           v1.21.40 只看 _direct_rephrase（ing_rr >= 0.5）；
           对撞层第 5 圈 ing_rr=1% 但 self-check 报"ing被稀释"，
           走 streak 累积而非直接 idle。改为：
           _direct_rephrase or _sc_rephrase 都算复述。
  [fix-73 v3] _uncovered_streak 每层入口重置：
           v1.21.40 里 streak 定义在 __init__，跨层不重置；
           元层第 3 圈显示"连续 3 次"（实际是修行层带来的）。
           改：run_layer 入口重置为 0。
  [fix-70 v4] 打印文本跟随判据：
           v1.21.40 判据改成 >= 5，但打印文本仍写 ">= 6"。
           改为 ">= 5"。

使用方法：
  python patch_v1_21_41.py --src 元DGTF-V1.21.40.py --dst 元DGTF-V1.21.41.py
  python patch_v1_21_41.py --src 元DGTF-V1.21.40.py --dst 元DGTF-V1.21.41.py --force
"""

import argparse
import sys
from pathlib import Path


PATCHES = [
    # ============================================================
    # 1. 版本号
    # ============================================================
    (
        "版本号",
        '''__version__ = "1.21.40"''',
        '''__version__ = "1.21.41"''',
        True,
    ),

    # ============================================================
    # 2. docstring 顶部加 v1.21.41 说明
    # ============================================================
    (
        "docstring-v1.21.41",
        '''v1.21.40 相对 v1.21.39 的改动（v1.21.39 全跑暴露问题修复）：''',
        '''v1.21.41 相对 v1.21.40 的改动（v1.21.40 全跑暴露问题修复）：

  [fix-72 v3] 覆盖 self-check 判定的复述：
           v1.21.40 只看 _direct_rephrase（ing_rr >= 0.5）；
           对撞层第 5 圈 ing_rr=1% 但 self-check 报"ing被稀释"，
           走 streak 累积而非直接 idle。改为：
           _direct_rephrase or _sc_rephrase 都算复述。
  [fix-73 v3] _uncovered_streak 每层入口重置：
           v1.21.40 里 streak 定义在 __init__，跨层不重置；
           元层第 3 圈显示"连续 3 次"（实际是修行层带来的）。
           改：run_layer 入口重置为 0。
  [fix-70 v4] 打印文本跟随判据：
           v1.21.40 判据改成 >= 5，但打印文本仍写 ">= 6"。
           改为 ">= 5"。

v1.21.40 相对 v1.21.39 的改动（v1.21.39 全跑暴露问题修复）：''',
        True,
    ),

    # ============================================================
    # 3. [fix-73 v3] run_layer 入口重置 _uncovered_streak
    # ============================================================
    (
        "fix-73-v3-reset-streak",
        '''        def run_layer(entry: str, make_inp, n_rounds: int = 0) -> View:
            sp = _spiral_for(self.config, entry)''',
        '''        def run_layer(entry: str, make_inp, n_rounds: int = 0) -> View:
            # v1.21.41 [fix-73 v3] 每层入口重置未深入方向 streak
            #   避免跨层污染（v1.21.40 元层第 3 圈曾显示"连续 3 次"，
            #   实际是修行层带过来的 streak）。
            self._uncovered_streak = 0
            sp = _spiral_for(self.config, entry)''',
        True,
    ),

    # ============================================================
    # 4. [fix-70 v4] 打印文本 >= 6 → >= 5
    # ============================================================
    (
        "fix-70-v4-print-text",
        '''                    self.vp(f"   ⚑ [self-check 联动] 可疑候选 "
                            f"{len(_sc_c_list)} >= 6，"
                            f"追加 candidates_backfilled")''',
        '''                    # v1.21.41 [fix-70 v4] 打印文本跟随判据（>= 5）
                    self.vp(f"   ⚑ [self-check 联动] 可疑候选 "
                            f"{len(_sc_c_list)} >= 5，"
                            f"追加 candidates_backfilled")''',
        True,
    ),

    # ============================================================
    # 5. [fix-72 v3] 覆盖 self-check 判定的复述
    # ============================================================
    (
        "fix-72-v3-cover-sc-rephrase",
        '''            # v1.21.40 [fix-72 v2] 扩展到 both 层
            _is_meta_or_duel = (entry in ("all", "both"))
            if _is_meta_or_duel and _direct_rephrase:
                # 元层 ing 是"整体 vs 局部"对撞，对撞层 ing 是
                # "view0 vs view1"对撞；两层的复述都是常态。
                # 直接判 idle，不累积 streak。
                view.idle = True
                self._rephrased_streak = 0
                if getattr(self, "verbose", False):
                    _layer_label = "元层" if entry == "all" else "对撞层"
                    print(f"   ⏸ [fix-72 v2] {_layer_label} ing 复述"
                          f"直接判 idle（ing_rr={_rr_str}），"
                          f"不累积 streak")''',
        '''            # v1.21.40 [fix-72 v2] 扩展到 both 层
            # v1.21.41 [fix-72 v3] 覆盖 self-check 判定的复述
            #   对撞层第 5 圈 ing_rr=1%（< 0.5）但 self-check 报
            #   "ing被后续&稀释"；_direct_rephrase=False 而
            #   _sc_rephrase=True，原逻辑走 streak 累积路径。
            _is_meta_or_duel = (entry in ("all", "both"))
            _rephrase_detected = _direct_rephrase or _sc_rephrase
            if _is_meta_or_duel and _rephrase_detected:
                # 元层 ing 是"整体 vs 局部"对撞，对撞层 ing 是
                # "view0 vs view1"对撞；两层的复述都是常态。
                # 直接判 idle，不累积 streak。
                view.idle = True
                self._rephrased_streak = 0
                if getattr(self, "verbose", False):
                    _layer_label = "元层" if entry == "all" else "对撞层"
                    _why = ("direct" if _direct_rephrase
                            else "self-check")
                    print(f"   ⏸ [fix-72 v3] {_layer_label} ing 复述"
                          f"直接判 idle（why={_why}, "
                          f"ing_rr={_rr_str}），不累积 streak")''',
        True,
    ),
]


def apply_patch(src, patches):
    applied = []
    failed = []
    for name, old, new, required in patches:
        cnt = src.count(old)
        if cnt == 0:
            if required:
                failed.append((name, "old 串未找到"))
            continue
        if cnt > 1:
            failed.append((name, f"old 串出现 {cnt} 次（应为 1 次）"))
            continue
        src = src.replace(old, new, 1)
        applied.append(name)
    return src, applied, failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True,
                    help="源文件（v1.21.40）")
    ap.add_argument("--dst", required=True,
                    help="输出文件（v1.21.41）")
    ap.add_argument("--force", action="store_true",
                    help="目标文件已存在时也覆盖")
    args = ap.parse_args()

    src_path = Path(args.src)
    dst_path = Path(args.dst)

    if not src_path.exists():
        print(f"[X] 源文件不存在：{src_path}")
        sys.exit(1)
    if dst_path.exists() and not args.force:
        print(f"[X] 目标文件已存在：{dst_path}")
        print("    加 --force 覆盖，或换一个目标名。")
        sys.exit(1)

    src = src_path.read_text(encoding="utf-8")
    new_src, applied, failed = apply_patch(src, PATCHES)

    if failed:
        print(f"[X] {len(failed)} 处失败，未写入任何改动：")
        for name, why in failed:
            print(f"    - {name}：{why}")
        print()
        print("请检查源文件是否是 v1.21.40。")
        sys.exit(1)

    dst_path.write_text(new_src, encoding="utf-8")
    print(f"[OK] 已应用 {len(applied)} 处改动：")
    for name in applied:
        print(f"    - {name}")
    print(f"\n[OK] 已写出：{dst_path}")
    print(f"\n下一步建议：")
    print(f"  python -m py_compile {dst_path}")
    print(f"  （若无输出即语法通过，然后可以跑一轮验证）")


if __name__ == "__main__":
    main()