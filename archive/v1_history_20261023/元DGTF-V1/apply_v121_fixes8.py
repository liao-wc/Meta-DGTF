#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes8.py

只做一件事：_probe_research 的探针打印循环里加一行 covers 显示，
用于验证 fixes7 的 covers 字段是否被 LLM 正确填充。

不改任何逻辑、schema、判据，只加打印。

用法:
    python apply_v121_fixes8.py 元DGTF-V1.21.5.py --dry-run
    python apply_v121_fixes8.py 元DGTF-V1.21.5.py
"""
from __future__ import annotations
import argparse
import shutil
import sys
from pathlib import Path
from typing import List, Tuple

PATCHES: List[Tuple[str, str, str]] = []

PATCHES.append((
    "fixes8 · _probe_research 打印 covers",
    '''        for p in out:
            self.vp(f"   🌱 {p['question']}")
            self.vp(f"      ↩ 回来：{p['link']}｜增益{p['expected_gain']}")
        for e in view.engagements:
            self.vp(f"   🤝 推进：子问题[{e['sub_id']}] {e['target'][:40]}（{e['how']}）")''',
    '''        for p in out:
            self.vp(f"   🌱 {p['question']}")
            self.vp(f"      ↩ 回来：{p['link']}｜增益{p['expected_gain']}")
            # v1.21.5 [fixes8] 打印 covers，用于验证 fixes7 字段是否被填
            if "covers" in p:
                self.vp(f"      ✓ covers={p['covers']}")
        for e in view.engagements:
            self.vp(f"   🤝 推进：子问题[{e['sub_id']}] {e['target'][:40]}（{e['how']}）")''',
))


def apply_patches(text: str) -> Tuple[str, list, list]:
    applied, skipped, failed = [], [], []
    for name, old, new in PATCHES:
        if old not in text:
            if new in text:
                skipped.append(name)
                continue
            failed.append(name)
            continue
        cnt = text.count(old)
        if cnt > 1:
            failed.append(f"{name}（锚点出现 {cnt} 次，不唯一）")
            continue
        text = text.replace(old, new, 1)
        applied.append(name)
    return text, applied, skipped + failed


def main():
    ap = argparse.ArgumentParser(description="fixes8 只加 covers 打印")
    ap.add_argument("target", nargs="?", default="元DGTF-V1.21.5.py")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    path = Path(args.target)
    if not path.exists():
        print(f"✗ 找不到文件：{path}", file=sys.stderr)
        sys.exit(1)

    orig = path.read_text(encoding="utf-8")
    new_text, applied, problems = apply_patches(orig)

    print(f"目标文件：{path}")
    print(f"补丁总数：{len(PATCHES)}")
    print(f"已应用  ：{len(applied)}")
    for n in applied:
        print(f"   ✓ {n}")
    if problems:
        print(f"\n未应用  ：{len(problems)}")
        for n in problems:
            print(f"   ✗ {n}")
        print("\n中止：锚点不匹配，未写文件。")
        sys.exit(2)

    if args.dry_run:
        print("\n[dry-run] 未写文件。")
        return

    bak = path.with_suffix(path.suffix + ".bak8")
    shutil.copy2(path, bak)
    path.write_text(new_text, encoding="utf-8")

    print(f"\n已写回：{path}")
    print(f"已备份：{bak}")
    print("\n验证：")
    print('  python 元DGTF-V1.21.5.py "我们所处的世界是真的是吗？" '
          '--route "1" --rounds "1:2" --debug '
          '2>&1 | Tee-Object -FilePath run_fix8.log')
    print("\n跑完查：")
    print('  Select-String -Path run_fix8.log -Pattern "covers="')


if __name__ == "__main__":
    main()