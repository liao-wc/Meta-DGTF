#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bump_and_patch_127.py — 生成元DGTF v1.21.27，不覆盖源文件。

用法：
  python bump_and_patch_127.py 元DGTF-V1.21.26.py

对应 v1.21.27 改动（单参数调整）：
  [fix-26] new_item_overlap 从 0.5 提到 0.55：
           A/B 判据更宽松（少判重复），C 作为唯一终止判据。
           结果：只有当 LLM 明确说"无新维度"时才停。
"""

import re
import sys
import py_compile
from pathlib import Path


def bump_patch(ver: str) -> str:
    parts = ver.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"不认识的版本号格式: {ver!r}（期望 X.Y.Z）")
    parts[2] = str(int(parts[2]) + 1)
    return ".".join(parts)


def new_filename(src: Path, old_ver: str, new_ver: str) -> Path:
    stem = src.stem
    if old_ver in stem:
        new_stem = stem.replace(old_ver, new_ver)
    else:
        new_stem = f"{stem}_v{new_ver}"
    return src.parent / f"{new_stem}{src.suffix}"


PATCHES = []


# ---------- fix-26：new_item_overlap 0.5 → 0.55 ----------
PATCHES.append((
    "fix-26 new_item_overlap 0.5 → 0.55",
    r'''        # v1.21.26 [fix-23, 方案 B] _overlap_coef 阈值：
        #   overlap coefficient = |A∩B| / min(|A|,|B|)，
        #   对长短不均的句子更宽容，是 new_amps 判定的主判据
        "new_item_overlap": 0.5,''',
    r'''        # v1.21.27 [fix-26] 从 0.5 提到 0.55：
        #   放宽 A/B 判据（少判重复），C（LLM 结构维度判断）成为唯一
        #   终止判据。结果：只有 LLM 明确说"无新维度"时才停，
        #   A/B 只在措辞高度相近时兜底。
        "new_item_overlap": 0.55,''',
))


# ============================================================
# 版本号 + docstring 更新
# ============================================================
def make_version_patches(old_ver: str, new_ver: str):
    patches = []

    # v1.21.26 的头部 docstring 第一段是：
    #   元 DGTF · v1.21.26
    #
    #   v1.21.26 相对 v1.21.25 的改动（研究层停止条件精确化，A+B+C 三条一起）：
    old_header = (
        f'元 DGTF · v{old_ver}\n\n'
        f'v{old_ver} 相对 v1.21.25 的改动'
        f'（研究层停止条件精确化，A+B+C 三条一起）：'
    )
    new_header = (
        f'元 DGTF · v{new_ver}\n\n'
        f'v{new_ver} 相对 v{old_ver} 的改动（单参数调整）：\n'
        '\n'
        '  [fix-26] new_item_overlap 从 0.5 提到 0.55：\n'
        '   放宽 A/B 判据（少判重复），C（LLM 结构维度判断）\n'
        '   成为唯一终止判据。结果：只有 LLM 明确说"无新维度"时才停。\n'
        '\n'
        f'v{old_ver} 相对 v1.21.25 的改动'
        f'（研究层停止条件精确化，A+B+C 三条一起）：'
    )
    patches.append(("版本号 docstring 头部更新", old_header, new_header))

    old_v = f'__version__ = "{old_ver}"'
    new_v = f'__version__ = "{new_ver}"'
    patches.append((f"__version__ {old_ver} → {new_ver}", old_v, new_v))

    return patches


# ============================================================
# 主流程
# ============================================================
def main():
    if len(sys.argv) < 2:
        print("用法: python bump_and_patch_127.py <源文件>")
        print("例如: python bump_and_patch_127.py 元DGTF-V1.21.26.py")
        sys.exit(1)

    src = Path(sys.argv[1])
    if not src.exists():
        print(f"✗ 源文件不存在: {src}")
        sys.exit(1)

    text = src.read_text(encoding="utf-8")

    m = re.search(r'^__version__\s*=\s*["\']([\d.]+)["\']',
                  text, re.MULTILINE)
    if not m:
        print("✗ 未找到 __version__ 定义")
        sys.exit(1)
    old_ver = m.group(1)
    new_ver = bump_patch(old_ver)
    print(f"源文件: {src}")
    print(f"版本:   {old_ver} → {new_ver}")

    dst = new_filename(src, old_ver, new_ver)
    if dst.exists():
        print(f"\n✗ 目标文件已存在: {dst}")
        print("   请删除或重命名后重试（不覆盖任何文件）")
        sys.exit(1)
    print(f"输出:   {dst}")
    print()

    all_patches = make_version_patches(old_ver, new_ver) + PATCHES

    failed = []
    for i, (name, old, new) in enumerate(all_patches, 1):
        n = text.count(old)
        if n == 0:
            failed.append((i, name, "未找到匹配"))
            print(f"✗ [{i:02d}] {name} — 未找到匹配")
            continue
        if n > 1:
            failed.append((i, name, f"匹配 {n} 次（预期 1 次）"))
            print(f"✗ [{i:02d}] {name} — 匹配 {n} 次（预期 1 次）")
            continue
        text = text.replace(old, new, 1)
        print(f"✓ [{i:02d}] {name}")

    if failed:
        print("\n" + "=" * 60)
        print("以下补丁块失败，未写出任何文件：")
        for i, name, reason in failed:
            print(f"  ✗ [{i:02d}] {name}: {reason}")
        print("=" * 60)
        print(f"\n请确认源文件是 元DGTF-V1.21.26 的原始未改动版本。")
        print("源文件保持原样，未做任何写入。")
        sys.exit(1)

    dst.write_text(text, encoding="utf-8")
    print(f"\n已写出新文件: {dst}")

    try:
        py_compile.compile(str(dst), doraise=True)
        print("✓ 语法校验通过")
    except py_compile.PyCompileError as e:
        dst.unlink()
        print(f"\n✗ 语法校验失败，已删除新文件：{e}")
        print("   源文件未受影响。")
        sys.exit(1)

    print("\n" + "=" * 60)
    print(f"✅ 完成：{src.name} → {dst.name}")
    print(f"   源文件未被修改")
    print("=" * 60)
    print("\n下一步：")
    print(f"  python {dst.name}")
    print("\n冒烟测试观察点（route=1, rounds=12）：")
    print("  · A/B 判据更宽松 → '连续无新增 &' 增长更慢")
    print("  · C（结构饱和度）成为主停止判据")
    print("  · 研究层可能多跑 1-2 圈才停")
    print("  · 对比 v1.21.26 的 3 圈，看是否 4-5 圈")


if __name__ == "__main__":
    main()