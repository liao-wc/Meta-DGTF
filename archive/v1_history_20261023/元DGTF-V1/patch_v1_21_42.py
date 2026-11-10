#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF v1.21.42 patch 脚本

从 v1.21.41 生成 v1.21.42。

本次改动（v1.21.41 全跑暴露问题修复）：
  [fix-73 v4] 改用层内局部变量：
           v1.21.41 用 self._uncovered_streak 在 run_layer
           入口重置，但元层第 3 圈仍显示"连续 3 次"——
           说明重置可能未真正生效（跨层污染残留）。
           改用 run_layer 内部的局部变量 uncovered_streak，
           天然隔离，不依赖入口重置。
  [fix-72 v4] 连续 2 圈 ing 复述 → 触发停止理由：
           v1.21.41 里 fix-72 v3 每圈都置位 view.idle=True，
           但停止路径走的是"无新增/悬置转稳"，idle 标记被忽略。
           新增 _meta_idle_streak 单独累积；连续 2 圈复述时，
           把"ing 连续 2 圈复述（层内空转）"加入 stop_reasons。

使用方法：
  python patch_v1_21_42.py --src 元DGTF-V1.21.41.py --dst 元DGTF-V1.21.42.py
  python patch_v1_21_42.py --src 元DGTF-V1.21.41.py --dst 元DGTF-V1.21.42.py --force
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
        '''__version__ = "1.21.41"''',
        '''__version__ = "1.21.42"''',
        True,
    ),

    # ============================================================
    # 2. docstring 顶部加 v1.21.42 说明
    # ============================================================
    (
        "docstring-v1.21.42",
        '''v1.21.41 相对 v1.21.40 的改动（v1.21.40 全跑暴露问题修复）：''',
        '''v1.21.42 相对 v1.21.41 的改动（v1.21.41 全跑暴露问题修复）：

  [fix-73 v4] 改用层内局部变量：
           v1.21.41 用 self._uncovered_streak 在 run_layer
           入口重置，但元层第 3 圈仍显示"连续 3 次"——
           说明重置可能未真正生效（跨层污染残留）。
           改用 run_layer 内部的局部变量 uncovered_streak，
           天然隔离，不依赖入口重置。
  [fix-72 v4] 连续 2 圈 ing 复述 → 触发停止理由：
           v1.21.41 里 fix-72 v3 每圈都置位 view.idle=True，
           但停止路径走的是"无新增/悬置转稳"，idle 标记被忽略。
           新增 _meta_idle_streak 单独累积；连续 2 圈复述时，
           把"ing 连续 2 圈复述（层内空转）"加入 stop_reasons。

v1.21.41 相对 v1.21.40 的改动（v1.21.40 全跑暴露问题修复）：''',
        True,
    ),

    # ============================================================
    # 3. [fix-73 v4] run_layer 入口改用局部变量
    # ============================================================
    (
        "fix-73-v4-local-var-init",
        '''        def run_layer(entry: str, make_inp, n_rounds: int = 0) -> View:
            # v1.21.41 [fix-73 v3] 每层入口重置未深入方向 streak
            #   避免跨层污染（v1.21.40 元层第 3 圈曾显示"连续 3 次"，
            #   实际是修行层带过来的 streak）。
            self._uncovered_streak = 0
            sp = _spiral_for(self.config, entry)''',
        '''        def run_layer(entry: str, make_inp, n_rounds: int = 0) -> View:
            # v1.21.42 [fix-73 v4] 改用层内局部变量，彻底避免跨层污染
            #   v1.21.41 用 self._uncovered_streak 在入口重置，
            #   但元层第 3 圈仍显示"连续 3 次"（重置未生效或另有累加）。
            #   改用局部变量 uncovered_streak，天然隔离，不依赖重置。
            uncovered_streak = 0
            # v1.21.42 [fix-72 v4] 每层重置连续复述计数
            self._meta_idle_streak = 0
            sp = _spiral_for(self.config, entry)''',
        True,
    ),

    # ============================================================
    # 4. [fix-73 v4] fix-73 检查块改用局部变量
    # ============================================================
    (
        "fix-73-v4-use-local",
        '''                    if _natural_rest_reason:
                        _missed = self._check_uncovered_directions(view)
                        if _missed:
                            self._uncovered_streak += 1
                            if self._uncovered_streak < 2:
                                self.vp(
                                    f"   ⚠️ [fix-73 v2] 自然安住待触发"
                                    f"（{_natural_rest_reason}），"
                                    f"但仍有 {len(_missed)} 条未深入方向"
                                    f"（第 {self._uncovered_streak} 次），"
                                    f"先不自然安住")
                                for _m in _missed[:3]:
                                    self.vp(f"      · {_m}")
                                # 不追加 stop_reasons，不停
                            else:
                                self.vp(
                                    f"   ⚠️ [fix-73 v2] 自然安住待触发"
                                    f"（{_natural_rest_reason}），"
                                    f"未深入方向连续 "
                                    f"{self._uncovered_streak} 次未消，"
                                    f"放行自然安住")
                                stop_reasons.append(_natural_rest_reason)
                        else:
                            self._uncovered_streak = 0
                            stop_reasons.append(_natural_rest_reason)''',
        '''                    if _natural_rest_reason:
                        _missed = self._check_uncovered_directions(view)
                        if _missed:
                            uncovered_streak += 1
                            if uncovered_streak < 2:
                                self.vp(
                                    f"   ⚠️ [fix-73 v4] 自然安住待触发"
                                    f"（{_natural_rest_reason}），"
                                    f"但仍有 {len(_missed)} 条未深入方向"
                                    f"（第 {uncovered_streak} 次），"
                                    f"先不自然安住")
                                for _m in _missed[:3]:
                                    self.vp(f"      · {_m}")
                                # 不追加 stop_reasons，不停
                            else:
                                self.vp(
                                    f"   ⚠️ [fix-73 v4] 自然安住待触发"
                                    f"（{_natural_rest_reason}），"
                                    f"未深入方向连续 "
                                    f"{uncovered_streak} 次未消，"
                                    f"放行自然安住")
                                stop_reasons.append(_natural_rest_reason)
                        else:
                            uncovered_streak = 0
                            stop_reasons.append(_natural_rest_reason)''',
        True,
    ),

    # ============================================================
    # 5. [fix-72 v4] fix-72 块累积 _meta_idle_streak
    # ============================================================
    (
        "fix-72-v4-accumulate",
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
        '''            # v1.21.40 [fix-72 v2] 扩展到 both 层
            # v1.21.41 [fix-72 v3] 覆盖 self-check 判定的复述
            # v1.21.42 [fix-72 v4] 连续 2 圈复述 → 触发停止理由
            _is_meta_or_duel = (entry in ("all", "both"))
            _rephrase_detected = _direct_rephrase or _sc_rephrase
            if _is_meta_or_duel and _rephrase_detected:
                # 元层/对撞层 ing 复述是常态；直接判 idle，不累积 streak。
                view.idle = True
                self._rephrased_streak = 0
                # v1.21.42 [fix-72 v4] 单独累积连续复述
                self._meta_idle_streak = (
                    getattr(self, "_meta_idle_streak", 0) + 1)
                if getattr(self, "verbose", False):
                    _layer_label = "元层" if entry == "all" else "对撞层"
                    _why = ("direct" if _direct_rephrase
                            else "self-check")
                    print(f"   ⏸ [fix-72 v3] {_layer_label} ing 复述"
                          f"直接判 idle（why={_why}, "
                          f"ing_rr={_rr_str}），不累积 streak"
                          f"（连续 {self._meta_idle_streak} 圈）")
            elif _is_meta_or_duel:
                # v1.21.42 [fix-72 v4] 未复述时重置连续计数
                self._meta_idle_streak = 0''',
        True,
    ),

    # ============================================================
    # 6. [fix-72 v4] 停止检查加"连续 2 圈复述"理由
    # ============================================================
    (
        "fix-72-v4-stop-reason",
        '''                # 软最大后自然安住
                if rounds_n > 1 and layer_no >= soft_max:
                    product = view.manifest or ""
                    # v1.21.40 [fix-73 v2] 先算自然安住候选理由''',
        '''                # v1.21.42 [fix-72 v4] 元层/对撞层连续 2 圈 ing 复述
                #   直接把该理由加进 stop_reasons，不被其他理由淹没。
                if (entry in ("all", "both")
                        and getattr(self, "_meta_idle_streak", 0) >= 2):
                    stop_reasons.append(
                        f"ing 连续 {self._meta_idle_streak} 圈复述"
                        f"（层内空转）")

                # 软最大后自然安住
                if rounds_n > 1 and layer_no >= soft_max:
                    product = view.manifest or ""
                    # v1.21.40 [fix-73 v2] 先算自然安住候选理由''',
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
                    help="源文件（v1.21.41）")
    ap.add_argument("--dst", required=True,
                    help="输出文件（v1.21.42）")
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
        print("请检查源文件是否是 v1.21.41。")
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