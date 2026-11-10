#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF v1.21.40 patch 脚本

从 v1.21.39 生成 v1.21.40。

本次改动（v1.21.39 全跑暴露问题修复）：
  [fix-70 v3] self-check 联动阈值 6 → 5：
           v1.21.39 阈值 6，本次修行/研究层各有 5 个可疑候选没抓到；
           改 5，让明显注水能触发。
  [fix-72 v2] 元层直接判 idle 扩展到 both 层：
           对撞层也是"两端相撞"，ing 复述同样是常态；
           本次对撞层 ing_rr 最高 43%，接近阈值。
           改为元层/对撞层都直接判 idle，不累积 streak。
  [fix-73 v2] 未深入方向检查挪到统一入口：
           v1.21.39 挂载点太窄——只挂在"产物相似度高"这一条停止路径上，
           而本次四层全部走了"悬置转稳"或"无新增"，一次没触发。
           改为"软最大后任何自然安住理由触发前，先检查未深入方向"。

使用方法：
  python patch_v1_21_40.py --src 元DGTF-V1.21.39.py --dst 元DGTF-V1.21.40.py
  python patch_v1_21_40.py --src 元DGTF-V1.21.39.py --dst 元DGTF-V1.21.40.py --force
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
        '''__version__ = "1.21.39"''',
        '''__version__ = "1.21.40"''',
        True,
    ),

    # ============================================================
    # 2. docstring 顶部加 v1.21.40 说明
    # ============================================================
    (
        "docstring-v1.21.40",
        '''v1.21.39 相对 v1.21.38 的改动（v1.21.38 全跑暴露问题修复）：''',
        '''v1.21.40 相对 v1.21.39 的改动（v1.21.39 全跑暴露问题修复）：

  [fix-70 v3] self-check 联动阈值 6 → 5：
           v1.21.39 阈值 6，本次修行/研究层各有 5 个可疑候选没抓到；
           改 5，让明显注水能触发。
  [fix-72 v2] 元层直接判 idle 扩展到 both 层：
           对撞层也是"两端相撞"，ing 复述同样是常态；
           本次对撞层 ing_rr 最高 43%，接近阈值。
           改为元层/对撞层都直接判 idle，不累积 streak。
  [fix-73 v2] 未深入方向检查挪到统一入口：
           v1.21.39 挂载点太窄——只挂在"产物相似度高"这一条停止路径上，
           而本次四层全部走了"悬置转稳"或"无新增"，一次没触发。
           改为"软最大后任何自然安住理由触发前，先检查未深入方向"。

v1.21.39 相对 v1.21.38 的改动（v1.21.38 全跑暴露问题修复）：''',
        True,
    ),

    # ============================================================
    # 3. [fix-70 v3] self-check 联动阈值 6 → 5
    # ============================================================
    (
        "fix-70-v3-threshold-5",
        '''            _sc_c_list = view.self_check.get("suspicious_candidates") or []
            if len(_sc_c_list) >= 6:
                if not any("candidates_backfilled" in f
                           for f in view.quality_flags):
                    view.quality_flags.append(
                        f"candidates_backfilled(sc:{len(_sc_c_list)})")''',
        '''            _sc_c_list = view.self_check.get("suspicious_candidates") or []
            # v1.21.40 [fix-70 v3] 阈值 6 → 5
            #   v1.21.39 修行/研究层各有 5 个可疑候选没抓到。
            if len(_sc_c_list) >= 5:
                if not any("candidates_backfilled" in f
                           for f in view.quality_flags):
                    view.quality_flags.append(
                        f"candidates_backfilled(sc:{len(_sc_c_list)})")''',
        True,
    ),

    # ============================================================
    # 4. [fix-72 v2] 扩展到 both 层
    # ============================================================
    (
        "fix-72-v2-extend-both",
        '''            _is_meta = (entry == "all")
            if _is_meta and _direct_rephrase:
                # 元层 ing 是整体 vs 局部对撞，复述是常态；
                # 直接判 idle，不累积 streak。
                view.idle = True
                self._rephrased_streak = 0
                if getattr(self, "verbose", False):
                    print(f"   ⏸ [fix-72] 元层 ing 复述直接判 idle"
                          f"（ing_rr={_rr_str}），不累积 streak")''',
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
        True,
    ),

    # ============================================================
    # 5. [fix-73 v2] 未深入方向检查挪到统一入口
    # ============================================================
    (
        "fix-73-v2-unified-entry",
        '''                # 软最大后自然安住
                if rounds_n > 1 and layer_no >= soft_max:
                    product = view.manifest or ""
                    if (prev_product and product
                            and _similar(prev_product, product, sim_thr)):
                        # v1.21.39 [fix-73] 先检查有没有漏掉的深入方向
                        _missed = self._check_uncovered_directions(view)
                        if _missed:
                            self._uncovered_streak += 1
                            if self._uncovered_streak < 2:
                                self.vp(
                                    f"   ⚠️ [fix-73] 产物相似，但仍有"
                                    f"{len(_missed)} 条未深入方向"
                                    f"（第 {self._uncovered_streak} 次），"
                                    f"先不自然安住")
                                for _m in _missed[:3]:
                                    self.vp(f"      · {_m}")
                                # 不追加 stop_reasons，不停
                            else:
                                self.vp(
                                    f"   ⚠️ [fix-73] 产物相似且未深入方向"
                                    f"连续 {self._uncovered_streak} 次未消，"
                                    f"自然安住")
                                stop_reasons.append("产物相似度高，自然安住")
                        else:
                            self._uncovered_streak = 0
                            stop_reasons.append("产物相似度高，自然安住")
                    else:
                        if entry == "both":
                            stable = [s for s in self.pools[entry].duel_suspensions
                                      if s.get("status") == "stable"]
                        else:
                            stable = [s for s in self.pools[entry].suspensions
                                      if s.get("status") == "stable"]
                        if len(stable) >= stable_need:
                            stop_reasons.append("悬置决定稳定，自然安住")
                    if not stop_reasons and view.idle:
                        idles += 1
                        if idles >= idle_limit:
                            if entry == "both":
                                stop_reasons.append("无新张力（材料耗尽）")
                            elif entry == "all":
                                stop_reasons.append("无新元决策（元决策耗尽）")
                            else:
                                stop_reasons.append("连续空转")
                    elif not view.idle:
                        idles = 0''',
        '''                # 软最大后自然安住
                if rounds_n > 1 and layer_no >= soft_max:
                    product = view.manifest or ""
                    # v1.21.40 [fix-73 v2] 先算自然安住候选理由
                    #   （不直接写入 stop_reasons；统一入口再决定是否放行）
                    _natural_rest_reason = ""
                    if (prev_product and product
                            and _similar(prev_product, product, sim_thr)):
                        _natural_rest_reason = "产物相似度高，自然安住"
                    else:
                        if entry == "both":
                            stable = [s for s in self.pools[entry].duel_suspensions
                                      if s.get("status") == "stable"]
                        else:
                            stable = [s for s in self.pools[entry].suspensions
                                      if s.get("status") == "stable"]
                        if len(stable) >= stable_need:
                            _natural_rest_reason = "悬置决定稳定，自然安住"
                    # v1.21.40 [fix-73 v2] 统一入口：
                    #   任何自然安住理由触发前，先检查未深入方向。
                    if _natural_rest_reason:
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
                            stop_reasons.append(_natural_rest_reason)
                    if not stop_reasons and view.idle:
                        idles += 1
                        if idles >= idle_limit:
                            if entry == "both":
                                stop_reasons.append("无新张力（材料耗尽）")
                            elif entry == "all":
                                stop_reasons.append("无新元决策（元决策耗尽）")
                            else:
                                stop_reasons.append("连续空转")
                    elif not view.idle:
                        idles = 0''',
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
                    help="源文件（v1.21.39）")
    ap.add_argument("--dst", required=True,
                    help="输出文件（v1.21.40）")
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
        print("请检查源文件是否是 v1.21.39。")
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