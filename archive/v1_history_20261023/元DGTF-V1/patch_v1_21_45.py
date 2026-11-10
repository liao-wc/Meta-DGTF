#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF v1.21.45 patch 脚本（修复版）

从 v1.21.44 生成 v1.21.45。

本次改动（v1.21.44 全跑暴露问题修复）：

  [fix-78] fix-72 v4 停止检查移到 stop_reasons 初始化后最优先位置，
           加详细诊断 print。旧的 fix-72 v4 检查用 `if False` 禁用
           （不改注释，避免匹配失败）。
  [fix-79] fix-72 v4 检查双保险：同时读参数和 view 属性，取最大值。
  [fix-80] 对撞层 soft_max 提高到 5（per_entry）。

使用方法：
  python patch_v1_21_45.py --src 元DGTF-V1.21.44.py --dst 元DGTF-V1.21.45.py
  python patch_v1_21_45.py --src 元DGTF-V1.21.44.py --dst 元DGTF-V1.21.45.py --force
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
        '''__version__ = "1.21.44"''',
        '''__version__ = "1.21.45"''',
        True,
    ),

    # ============================================================
    # 2. docstring
    # ============================================================
    (
        "docstring-v1.21.45",
        '''v1.21.44 相对 v1.21.43 的改动（v1.21.43 全跑暴露问题修复）：''',
        '''v1.21.45 相对 v1.21.44 的改动（v1.21.44 全跑暴露问题修复）：

  [fix-78] fix-72 v4 停止检查移到 stop_reasons 初始化后最优先位置，
           加详细诊断 print。旧检查用 `if False` 禁用。
  [fix-79] fix-72 v4 检查双保险：同时读参数和 view 属性，取最大值。
  [fix-80] 对撞层 soft_max 提高到 5（per_entry）。

v1.21.44 相对 v1.21.43 的改动（v1.21.43 全跑暴露问题修复）：''',
        True,
    ),

    # ============================================================
    # 3. [fix-79] _apply_view_to_pool 里同步写 view 属性
    # ============================================================
    (
        "fix-79-write-view-attr",
        '''                meta_idle_streak += 1
                if getattr(self, "verbose", False):
                    _layer_label = "元层" if entry == "all" else "对撞层"
                    _why = ("direct" if _direct_rephrase
                            else "self-check")
                    print(f"   ⏸ [fix-72 v3] {_layer_label} ing 复述"
                          f"直接判 idle（why={_why}, "
                          f"ing_rr={_rr_str}），不累积 streak"
                          f"（连续 {meta_idle_streak} 圈）")''',
        '''                meta_idle_streak += 1
                # v1.21.45 [fix-79] 双保险：同步写到 view 属性
                try:
                    view._meta_idle_streak = meta_idle_streak
                except Exception:
                    pass
                if getattr(self, "verbose", False):
                    _layer_label = "元层" if entry == "all" else "对撞层"
                    _why = ("direct" if _direct_rephrase
                            else "self-check")
                    print(f"   ⏸ [fix-72 v3] {_layer_label} ing 复述"
                          f"直接判 idle（why={_why}, "
                          f"ing_rr={_rr_str}），不累积 streak"
                          f"（连续 {meta_idle_streak} 圈）")''',
        True,
    ),

    # ============================================================
    # 4. [fix-79] 未复述分支也写 view 属性（重置为 0）
    # ============================================================
    (
        "fix-79-write-view-attr-reset",
        '''            elif _is_meta_or_duel:
                # v1.21.42 [fix-72 v4] 未复述时重置连续计数
                meta_idle_streak = 0''',
        '''            elif _is_meta_or_duel:
                # v1.21.42 [fix-72 v4] 未复述时重置连续计数
                meta_idle_streak = 0
                # v1.21.45 [fix-79] 同步重置 view 属性
                try:
                    view._meta_idle_streak = 0
                except Exception:
                    pass''',
        True,
    ),

    # ============================================================
    # 5. [fix-78] 把 fix-72 v4 检查移到 stop_reasons 初始化后最优先位置
    # ============================================================
    (
        "fix-78-move-check-earlier",
        '''                # 停止判断（聚合所有命中理由）
                stop_reasons: List[str] = []
                if _total_rounds > 1 and r_idle_limit > 0:''',
        '''                # 停止判断（聚合所有命中理由）
                stop_reasons: List[str] = []
                # v1.21.45 [fix-78] fix-72 v4 检查移到最优先位置
                #   双保险读参数 + view 属性，取最大值
                _mi_from_view = getattr(view, "_meta_idle_streak", 0)
                _mi_effective = max(meta_idle_streak, _mi_from_view)
                if entry in ("all", "both"):
                    if getattr(self, "verbose", False):
                        print(f"   🔬 [fix-78 diag] entry={entry} "
                              f"meta_idle_streak(参数)={meta_idle_streak} "
                              f"meta_idle_streak(view)={_mi_from_view} "
                              f"effective={_mi_effective}")
                    if _mi_effective >= 2:
                        stop_reasons.append(
                            f"ing 连续 {_mi_effective} 圈复述"
                            f"（层内空转）")
                if _total_rounds > 1 and r_idle_limit > 0:''',
        True,
    ),

    # ============================================================
    # 6. [fix-78] 用 `if False` 禁用旧的 fix-72 v4 检查
    # ============================================================
    (
        "fix-78-disable-old-check",
        '''                if (entry in ("all", "both")
                        and meta_idle_streak >= 2):''',
        '''                # v1.21.45 [fix-78] 旧检查已移到 stop_reasons
                #   初始化后最优先位置，此处禁用（保留代码以便回滚）
                if False and (entry in ("all", "both")
                        and meta_idle_streak >= 2):''',
        True,
    ),

    # ============================================================
    # 7. [fix-80] 对撞层 soft_max 提高到 5
    # ============================================================
    (
        "fix-80-soft-max-both",
        '''        "per_entry": {
            "0": {"hard_max": 6},
            "all": {"stable_layers": 2},
        },''',
        '''        "per_entry": {
            "0": {"hard_max": 6},
            "both": {"soft_max": 5},
            "all": {"stable_layers": 2},
        },''',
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
                snippet = old.replace("\n", "⏎")[:100]
                failed.append((name, f"old 串未找到 | 开头：{snippet!r}"))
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
                    help="源文件（v1.21.44）")
    ap.add_argument("--dst", required=True,
                    help="输出文件（v1.21.45）")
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
        print("请把上面每一条失败项的「开头」片段拿到源文件里 grep。")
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