# -*- coding: utf-8 -*-
from pathlib import Path
p = Path("CHANGELOG.md")
t = p.read_text(encoding="utf-8")
head = ("【App 2.15.96（2026-11-20，GUARD BINDING · 开关绑定SA总守护）】· 引擎 V2.4.1\n"
        "【守护】Super Agent守护开关同步启停 app_chief_guardian；新增 /api/sa/chief_guardian；UI 合并状态。\n")
if "App 2.15.96" not in t:
    p.write_text(head + t, encoding="utf-8")
for rel in ("docs/项目状态快照_20261116.md",
            "docs/能力与证据矩阵_20261030.md",
            "docs/动态配置总览_20261031.md"):
    f = Path(rel)
    if f.is_file():
        s = f.read_text(encoding="utf-8", errors="replace")
        n = s.count("2.15.95")
        if n:
            f.write_text(s.replace("2.15.95", "2.15.96"), encoding="utf-8")
        print(rel, n)
