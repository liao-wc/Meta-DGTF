#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""修复 元DGTF-V1.21.32.py 中 [9] 与 [10] 两处遗漏。"""
import sys
from pathlib import Path

PATH = Path("元DGTF-V1.21.32.py")

if not PATH.exists():
    print("[X] 文件不存在：" + str(PATH))
    sys.exit(1)

text = PATH.read_text(encoding="utf-8")

# ---------- [9] 在 idle_new_amp = max(...) 后插入 sat_override = True ----------
old9 = (
    '                    if sat_verdict is False:\n'
    '                        idle_new_amp = max(idle_new_amp, r_idle_limit)\n'
)
new9 = (
    '                    if sat_verdict is False:\n'
    '                        idle_new_amp = max(idle_new_amp, r_idle_limit)\n'
    '                        sat_override = True\n'
)

# ---------- [10] 用 sat_override 分支包起停止理由 ----------
old10 = (
    '                if rounds_n > 1 and r_idle_limit > 0:\n'
    '                    if idle_new_amp >= r_idle_limit:\n'
    '                        stop_reasons.append(\n'
    '                            f"连续 {idle_new_amp} 轮无新 &（沉淀完了）")\n'
)
new10 = (
    '                if rounds_n > 1 and r_idle_limit > 0:\n'
    '                    if idle_new_amp >= r_idle_limit:\n'
    '                        if sat_override:\n'
    '                            stop_reasons.append(\n'
    '                                f"结构饱和度判定连续无新维度")\n'
    '                        else:\n'
    '                            stop_reasons.append(\n'
    '                                f"连续 {idle_new_amp} 轮无新 &（沉淀完了）")\n'
)

for tag, old, new in (("[9]", old9, new9), ("[10]", old10, new10)):
    cnt = text.count(old)
    if cnt == 0:
        print("[X] " + tag + " 锚点未找到。以下是该锚点的 repr：")
        print(repr(old))
        sys.exit(2)
    if cnt > 1:
        print("[X] " + tag + " 锚点不唯一（命中 " + str(cnt) + " 次）")
        sys.exit(3)
    text = text.replace(old, new, 1)
    print("[OK] " + tag + " 已修复")

# 语法校验
try:
    compile(text, str(PATH), "exec")
    print("[OK] 语法通过")
except SyntaxError as e:
    print("[X] line {}: {}".format(e.lineno, e.msg))
    lines = text.splitlines()
    lo = max(0, (e.lineno or 1) - 3)
    hi = min(len(lines), (e.lineno or 1) + 2)
    for j in range(lo, hi):
        marker = ">>>" if j == (e.lineno or 1) - 1 else "   "
        print("   {} {:5d}| {}".format(marker, j + 1, lines[j]))
    sys.exit(4)

PATH.write_text(text, encoding="utf-8")
print("[OK] 已写回 " + str(PATH))