#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes9.py · v1.21.6

两件事：

  [fixes9-A] expand_imbalanced 分层
    现状：candidates 全为同一个 attribute 时一律报 expand_imbalanced，
          措辞像故障。但阴/阳视角 prompt 明确允许输出「（无）」——
          单边无新候选是合法行为。
    修法：按单边候选数分层
      单边 ≥5 条 → expand_imbalanced_benign（这一圈问题性质决定，非失败）
      单边 <5 条 → expand_imbalanced（疑似 LLM 偷懒）
    _quality_verdict 相应分层措辞。

  [fixes9-B] 命令行拼写提示
    场景：--rounds 拼成 --roudsn、或误用 -- 分隔符，导致参数被
          argparse 当作位置参数拼进 question，静默使用默认值。
    修法：在 main() 检测 question 里是否混入「rou* 数字」等模式，
          命中即打印提示，不中止。

  [version] __version__ 从 "1.21.5" 升为 "1.21.6"

用法:
    python apply_v121_fixes9.py 元DGTF-V1.21.5.py --dry-run
    python apply_v121_fixes9.py 元DGTF-V1.21.5.py
    # 成功后建议：
    #   copy 元DGTF-V1.21.5.py 元DGTF-V1.21.6.py
"""
from __future__ import annotations
import argparse
import shutil
import sys
from pathlib import Path
from typing import List, Tuple

PATCHES: List[Tuple[str, str, str]] = []

# ── A-1 · _quality_check 分层
PATCHES.append((
    "A-1 · expand_imbalanced 分层判据",
    '''        avals = [c.get("attribute", "0") for c in view.candidates]
        if avals and len(set(avals)) == 1:
            flags.append("expand_imbalanced")''',
    '''        # v1.21.6 [fixes9-A] expand_imbalanced 分层：
        #   单边候选 ≥5 → benign（这一圈问题性质决定，非失败）
        #   单边候选 <5 → imbalanced（疑似 LLM 偷懒）
        avals = [c.get("attribute", "0") for c in view.candidates]
        if avals and len(set(avals)) == 1:
            if len(avals) >= 5:
                flags.append("expand_imbalanced_benign")
            else:
                flags.append("expand_imbalanced")''',
))

# ── A-2 · _quality_verdict 分层
PATCHES.append((
    "A-2 · _quality_verdict 分层措辞",
    '''        if has("expand_imbalanced"):
            return "阴阳展开批次不均：某一边几乎没产出候选"''',
    '''        # v1.21.6 [fixes9-A] 先检查 benign（更具体），再检查 imbalanced
        if "expand_imbalanced_benign" in flags:
            return ("阴阳展开单边：另一边输出足够多，"
                    "可能是这一圈问题性质决定（非失败）")
        if has("expand_imbalanced"):
            return ("阴阳展开批次不均：某一边几乎没产出候选"
                    "（单边输出也少，疑似 LLM 偷懒）")''',
))

# ── B · 命令行拼写检测
PATCHES.append((
    "B · main() 检测命令行参数拼写混入",
    '''        if not question:
            return

    print(f"\\n{'═'*60}")''',
    '''        if not question:
            return

    # v1.21.6 [fixes9-B] 检测问题文本里是否混入了命令行参数拼写错误
    #   场景：--rounds 拼成 --roudsn，或误用 -- 分隔符，
    #   导致参数被 argparse 当作位置参数拼进 question。
    _sus = re.search(
        r"\\b(rou[a-zA-Z]{0,5}|route|keep|channels|config|quiet|debug)\\b"
        r"\\s+[\\d:,]",
        question, re.IGNORECASE)
    if _sus:
        print(f"\\n⚠️  问题文本里疑似混入命令行参数：{_sus.group(0)!r}")
        print(f"   完整问题 = {question!r}")
        print("   提示：若想传 --rounds，请写完整形式：")
        print('     --rounds "0:2,1:3,both:2,all:2"')
        print("   若这确实是问题的一部分，忽略本提示继续。\\n")

    print(f"\\n{'═'*60}")''',
))

# ── version · 升版
PATCHES.append((
    "version · __version__ 升到 1.21.6",
    '''__version__ = "1.21.5"''',
    '''__version__ = "1.21.6"''',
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
    ap = argparse.ArgumentParser(description="fixes9：A+B+version")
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

    bak = path.with_suffix(path.suffix + ".bak9")
    shutil.copy2(path, bak)
    path.write_text(new_text, encoding="utf-8")

    print(f"\n已写回：{path}")
    print(f"已备份：{bak}")
    print("\n建议重命名，让文件名与版本号一致：")
    print(f"  copy {path.name} 元DGTF-V1.21.6.py")
    print("\n验证：")
    print('  python 元DGTF-V1.21.6.py "我们所处的世界是真的是吗？" '
          '--rounds "0:2,1:3,both:2,all:2" '
          '2>&1 | Tee-Object -FilePath run_fix9.log')
    print("\n期望：")
    print("  · 顶部显示 元 DGTF v1.21.6")
    print("  · 单边输出 ≥5 条时，线索为 expand_imbalanced_benign，")
    print("    措辞为「阴阳展开单边：另一边输出足够多，可能是这一圈问题性质决定（非失败）」")
    print("  · 故意敲错：--roudsn \"0\" → 顶部提示「疑似混入命令行参数」")


if __name__ == "__main__":
    main()