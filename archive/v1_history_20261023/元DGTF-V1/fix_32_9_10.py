#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""修复 元DGTF-V1.21.32.py 中 [9] 与 [10] 两处粘连（正则版）。"""
import re
import sys
from pathlib import Path

PATH = Path("元DGTF-V1.21.32.py")

if not PATH.exists():
    print("[X] 文件不存在：" + str(PATH))
    sys.exit(1)

text = PATH.read_text(encoding="utf-8")

# ---- [9] sat_override = True  粘连  self.vp(...) ----
pat9 = re.compile(r'sat_override = True(?P<ws>[ \t]+)self\.vp\(')
n9 = len(pat9.findall(text))
if n9 == 0:
    print("[X] [9] 未找到粘连处（可能已修好）")
else:
    text, cnt = pat9.subn(
        'sat_override = True\n                        self.vp(',
        text, count=1)
    print("[OK] [9] 已修复（命中 {} 处）".format(n9))

# ---- [10] （沉淀完了）")  粘连  if idle_new_thread ... ----
pat10 = re.compile(r'（沉淀完了）"\)(?P<ws>[ \t]+)if idle_new_thread')
n10 = len(pat10.findall(text))
if n10 == 0:
    print("[X] [10] 未找到粘连处（可能已修好）")
else:
    text, cnt = pat10.subn(
        '（沉淀完了）")\n                    if idle_new_thread',
        text, count=1)
    print("[OK] [10] 已修复（命中 {} 处）".format(n10))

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