#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""验证磁盘上的 DGTF 文件里到底有没有第二视角代码。"""
import hashlib
import os
from datetime import datetime
from pathlib import Path

f = Path(r"C:\Users\18432\Desktop\DGTF v6.71 (SP2).py")

if not f.exists():
    print(f"❌ 文件不存在：{f}")
    raise SystemExit(1)

text = f.read_text(encoding="utf-8")
size = f.stat().st_size
mtime = datetime.fromtimestamp(f.stat().st_mtime)
md5 = hashlib.md5(text.encode("utf-8")).hexdigest()

print(f"文件：{f}")
print(f"大小：{size} 字节")
print(f"修改：{mtime.strftime('%Y-%m-%d %H:%M:%S')}")
print(f"MD5 ：{md5}")
print()

checks = [
    ("🐛", "debug 打印"),
    ("should_trigger", "触发条件变量"),
    ("# 7.1 第二视角系统", "7.1 段锚点"),
    ("_run_cross_view_check", "跨视角入口方法"),
    ("_spiral_core", "共享螺旋核心"),
    ("second_perspective", "配置字段"),
    ('"trigger": "after_main_end"', "DEFAULT_CONFIG 新值"),
]

print("关键字符串出现次数：")
for s, desc in checks:
    n = text.count(s)
    flag = "✓" if n > 0 else "✗"
    print(f"  {flag} {desc:20s} | {s!r:35s} × {n}")

# 找出 7.1 段附近实际代码
idx = text.find("# 7.1 第二视角系统")
if idx >= 0:
    print()
    print("=" * 60)
    print("# 7.1 段实际代码（前 800 字符）：")
    print("=" * 60)
    print(text[idx:idx + 800])
else:
    print()
    print("⚠️ 磁盘文件里根本没有 '# 7.1 第二视角系统'")
    # 打印 run() 里 all_view 附近
    idx2 = text.find("🎯 生成 (all)")
    if idx2 >= 0:
        print()
        print("run() 里 '🎯 生成 (all)' 后 600 字符：")
        print("-" * 60)
        print(text[idx2:idx2 + 600])