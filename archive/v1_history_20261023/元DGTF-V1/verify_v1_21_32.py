#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""校验 元DGTF-V1.21.32.py 的关键改动是否到位。"""
from pathlib import Path

PATH = Path("元DGTF-V1.21.32.py")
text = PATH.read_text(encoding="utf-8")
lines = text.splitlines()

checks = [
    ("版本号 v1.21.32",
     '__version__ = "1.21.32"' in text),

    ("[fix-43] _cross_round_dedup 定义",
     "def _cross_round_dedup(" in text),

    ("[fix-38] _all_candidate_drift_rate 定义",
     "def _all_candidate_drift_rate(" in text),

    ("[fix-42] convergence_window 配置",
     '"convergence_window": 2,' in text),

    ("[fix-42] dec 收敛窗口 _dec_conv_streak",
     "_dec_conv_streak" in text),

    ("[fix-42] und 收敛窗口 _und_conv_streak",
     "_und_conv_streak" in text),

    ("[fix-37] 合并后重跑质量闭环",
     "合并后二次去重" in text and "_dg.verbose = False" in text),

    ("[fix-39] all_yang 硬约束",
     "【★ v1.21.32 硬约束】" in text),

    ("[fix-40] 债务同步留痕",
     "unsynced_deferral" in text),

    ("[fix-41] sat_override 初始化",
     "sat_override = False" in text),

    ("[fix-41] sat_override 置 True",
     "sat_override = True" in text),
]

print("=" * 60)
print("元DGTF-V1.21.32.py  校验")
print("=" * 60)

ok = 0
fail = []
for name, passed in checks:
    tag = "[OK]  " if passed else "[!!]  "
    print(tag + name)
    if passed:
        ok += 1
    else:
        fail.append(name)

print("-" * 60)
print("通过 {}/{}".format(ok, len(checks)))

# 检查 sat_override 上下文的实际缩进
print("")
print("--- sat_override = True 上下文（前后 4 行） ---")
for i, ln in enumerate(lines):
    if "sat_override = True" in ln:
        lo = max(0, i - 2)
        hi = min(len(lines), i + 3)
        for j in range(lo, hi):
            marker = ">>>" if j == i else "   "
            print("{} {:5d}| {}".format(marker, j + 1, lines[j]))
        break

print("")
print("--- （沉淀完了）上下文（前后 4 行） ---")
for i, ln in enumerate(lines):
    if "（沉淀完了）" in ln:
        lo = max(0, i - 2)
        hi = min(len(lines), i + 3)
        for j in range(lo, hi):
            marker = ">>>" if j == i else "   "
            print("{} {:5d}| {}".format(marker, j + 1, lines[j]))
        break

print("")
if fail:
    print("未落地：")
    for n in fail:
        print("  - " + n)
    print("")
    print("说明：")
    print("  若 [fix-41] sat_override 未落地，[9] 补丁被跳过，")
    print("  文件仍可运行，只是停止理由不会写「结构饱和度判定」。")
    print("  若其他项未落地，请把上面 [!!] 行贴回来。")
else:
    print("全部 7 个 fix 均已落地。")