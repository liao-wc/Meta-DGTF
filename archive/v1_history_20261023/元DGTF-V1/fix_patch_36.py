#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最后修 patch_v1_21_36.py 的 289 行。"""
import re
import sys
from pathlib import Path

P = Path("patch_v1_21_36.py")
if not P.exists():
    print("[X] 找不到 patch_v1_21_36.py")
    sys.exit(1)

t = P.read_text(encoding="utf-8")

# 1) 精准改 289 行
old = '    "无推进"，所以 idle_stall 被重置，停止判据无法触发。",'
new = '    "无推进，所以 idle_stall 被重置，停止判据无法触发。",'
if t.count(old) == 1:
    t = t.replace(old, new, 1)
    print("[OK] 289 行已修")
elif t.count(old) == 0:
    print("[?] 289 行未找到（可能已修过）")
else:
    print("[X] 289 行出现多次，请手动改")
    sys.exit(2)

# 2) 全文扫描：找 汉字"，  或  ，汉字"  这类疑似残留
suspicious = []
for i, ln in enumerate(t.splitlines(), 1):
    # 找 汉字"， 或 ，汉字"
    if re.search(r'[\u4e00-\u9fa5]"，', ln) or \
       re.search(r'，[\u4e00-\u9fa5]"', ln):
        suspicious.append((i, ln))

if suspicious:
    print("[!] 疑似残留 {} 处（在 VERSION 段里可能是真问题）：".format(
        len(suspicious)))
    for n, ln in suspicious[:20]:
        print("    {:4d}| {}".format(n, ln))
    print("    （若这些行都在 VERSION_MD_LINES 段里，就是真问题）")
else:
    print("[OK] 无其它疑似")

# 3) 语法校验
try:
    compile(t, str(P), "exec")
    print("[OK] 语法通过")
except SyntaxError as e:
    print("[X] line {}: {}".format(e.lineno, e.msg))
    lines = t.splitlines()
    lo = max(0, (e.lineno or 1) - 2)
    hi = min(len(lines), (e.lineno or 1) + 1)
    for j in range(lo, hi):
        marker = ">>>" if j == (e.lineno or 1) - 1 else "   "
        print("   {} {:4d}| {}".format(marker, j + 1, lines[j]))
    sys.exit(3)

P.write_text(t, encoding="utf-8")
print("[OK] 已写回 " + str(P))