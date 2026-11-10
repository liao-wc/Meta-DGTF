#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最终修 patch_v1_21_36.py 的 VERSION_MD_LINES 段。
策略：逐行去掉 VERSION_MD_LINES 段中每行字符串内部的英文双引号。
先写回，再校验——即使校验失败文件也已修正，可继续诊断。
"""
import re
import sys
from pathlib import Path

P = Path("patch_v1_21_36.py")
if not P.exists():
    print("[X] 找不到 patch_v1_21_36.py")
    sys.exit(1)

# 备份原文件
B = P.with_suffix(".py.bak")
if not B.exists():
    B.write_text(P.read_text(encoding="utf-8"), encoding="utf-8")
    print("[OK] 已备份到 " + str(B))
else:
    print("[i] 备份已存在，跳过备份")

t = P.read_text(encoding="utf-8")
lines = t.split("\n")
new_lines = []
in_vml = False
changed = 0
for i, ln in enumerate(lines, 1):
    s = ln.strip()
    if "VERSION_MD_LINES" in ln and "[" in ln and "=" in ln:
        in_vml = True
        new_lines.append(ln)
        continue
    if in_vml and s == "]":
        in_vml = False
        new_lines.append(ln)
        continue
    if in_vml:
        m = re.match(r'^(\s*)"(.*)"(,?)\s*$', ln)
        if m:
            indent, body, tail = m.group(1), m.group(2), m.group(3)
            body2 = body.replace('"', '')
            if body2 != body:
                changed += 1
                print("    line {:4d}: 去掉内嵌引号".format(i))
            new_lines.append('{0}"{1}"{2}'.format(indent, body2, tail))
        else:
            new_lines.append(ln)
    else:
        new_lines.append(ln)

t2 = "\n".join(new_lines)

# 先写回，避免"改了但没保存"
P.write_text(t2, encoding="utf-8")
print("[OK] 已写回 {}（改动 {} 行）".format(P, changed))

# 再校验
try:
    compile(t2, str(P), "exec")
    print("[OK] 语法通过")
    print("")
    print("下一步：")
    print("    python patch_v1_21_36.py --src 元DGTF-V1.21.35.py "
          "--dst 元DGTF-V1.21.36.py --force")
except SyntaxError as e:
    print("[X] line {}: {}".format(e.lineno, e.msg))
    lines2 = t2.splitlines()
    lo = max(0, (e.lineno or 1) - 2)
    hi = min(len(lines2), (e.lineno or 1) + 1)
    for j in range(lo, hi):
        marker = ">>>" if j == (e.lineno or 1) - 1 else "   "
        print("   {} {:5d}| {}".format(marker, j + 1, lines2[j]))
    print("")
    print("[!] 文件已写回，但仍有语法错误。请把上面 line XX 贴给我。")
    sys.exit(3)