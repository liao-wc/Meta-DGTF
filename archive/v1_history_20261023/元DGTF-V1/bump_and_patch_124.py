#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bump_and_patch_124.py — 生成元DGTF v1.21.24，不覆盖源文件。

用法：
  python bump_and_patch_124.py 元DGTF-V1.21.23.py

对应 v1.21.24 改动（停止条件精确化，方向 A）：
  fix-16 双通道收敛不再单独触发停止——加上"且本圈无新 &"的前提。
         收敛是"达到门槛"，不是"走完了"。
         若本圈还在产出新结构，说明螺旋仍在长，不该停。
         同理，"双通道均停滞"也加上"且本圈无新 &"。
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


# ============================================================
# 补丁块
# ============================================================
PATCHES = []


# ---------- fix-16（a）：双通道收敛条件 ----------
PATCHES.append((
    "fix-16a 双通道收敛条件加'且本圈无新 &'前提",
    r'''                if (entry == "1"
                        and self.dec_tracker is not None
                        and self.und_tracker is not None
                        and self.dec_tracker.converged
                        and self.und_tracker.converged):
                    stop_reasons.append("研究层双通道均收敛")''',
    r'''                # v1.21.24 [fix-16] 双通道收敛不再单独触发停止：
                #   收敛是"达到门槛"，不是"走完了"。若本圈还在产新 &，
                #   说明螺旋仍在长，不该停。加"且本圈无新 &"的前提。
                if (entry == "1"
                        and self.dec_tracker is not None
                        and self.und_tracker is not None
                        and self.dec_tracker.converged
                        and self.und_tracker.converged
                        and idle_new_amp >= r_idle_limit):
                    stop_reasons.append("研究层双通道均收敛")''',
))


# ---------- fix-16（b）：双通道均停滞条件 ----------
PATCHES.append((
    "fix-16b 双通道均停滞条件加'且本圈无新 &'前提",
    r'''                # v1.21.19 [P2-2] 双通道未收敛但均已停滞
                if (entry == "1"
                        and self.dec_tracker is not None
                        and self.und_tracker is not None
                        and not (self.dec_tracker.converged
                                 and self.und_tracker.converged)
                        and self.dec_tracker.is_stalled()
                        and self.und_tracker.is_stalled()):
                    stop_reasons.append("双通道均停滞（qdist 无改善）")''',
    r'''                # v1.21.19 [P2-2] 双通道未收敛但均已停滞
                # v1.21.24 [fix-16] 同样加"且本圈无新 &"前提：
                #   若本圈还在产新 &，说明螺旋仍在长，不该以"停滞"为由停。
                if (entry == "1"
                        and self.dec_tracker is not None
                        and self.und_tracker is not None
                        and not (self.dec_tracker.converged
                                 and self.und_tracker.converged)
                        and self.dec_tracker.is_stalled()
                        and self.und_tracker.is_stalled()
                        and idle_new_amp >= r_idle_limit):
                    stop_reasons.append("双通道均停滞（qdist 无改善）")''',
))


# ============================================================
# 版本号 + docstring 更新
# ============================================================
def make_version_patches(old_ver: str, new_ver: str):
    patches = []

    old_header = (
        f'元 DGTF · v{old_ver}\n\n'
        f'v{old_ver} 相对 v1.21.22 的改动（研究层 1 条核心 fix）：'
    )
    new_header = (
        f'元 DGTF · v{new_ver}\n\n'
        f'v{new_ver} 相对 v{old_ver} 的改动（停止条件精确化）：\n'
        '\n'
        '  [fix-16] 双通道收敛不再单独触发停止——加上"且本圈无新 &"的前提。\n'
        '           收敛是"达到门槛"，不是"走完了"。\n'
        '           若本圈还在产出新结构，说明螺旋仍在长，不该停。\n'
        '           同理，"双通道均停滞"也加上"且本圈无新 &"。\n'
        '           效果：收敛与产出脱钩的问题被修复。\n'
        '\n'
        f'v{old_ver} 相对 v1.21.22 的改动（研究层 1 条核心 fix）：'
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
        print("用法: python bump_and_patch_124.py <源文件>")
        print("例如: python bump_and_patch_124.py 元DGTF-V1.21.23.py")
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
        print("\n请确认源文件是 元DGTF-V1.21.23 的原始未改动版本。")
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
    print("\n冒烟测试观察点（route=1, rounds=3）：")
    print("  · 若第 2 圈仍在产新 &，不应触发'双通道均收敛'停止")
    print("  · 收敛与'连续 N 轮无新 &'应在同一圈同时出现")
    print("  · 停止理由可能是：'连续 2 轮无新 & + 研究层双通道均收敛'")
    print("  · 研究层可能跑到第 3 圈或更久，直到真正无产出")


if __name__ == "__main__":
    main()