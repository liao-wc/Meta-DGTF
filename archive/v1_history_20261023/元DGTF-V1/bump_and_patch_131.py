#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bump_and_patch_131.py — 生成元DGTF v1.21.31，不覆盖源文件。

用法：
  python bump_and_patch_131.py 元DGTF-V1.21.30.py

对应 v1.21.31 改动（鲁棒性修复）：
  [fix-36] load_config 加 try/except：
           YAML 解析失败时不抛异常，改打详细警告 + 退回默认配置。
           附带：错误行列信息 + 常见原因提示。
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


# ---------- fix-36：load_config 加 try/except ----------
PATCHES.append((
    "fix-36 load_config 加 YAML 错误处理",
    r'''def load_config(path: str) -> dict:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if HAS_YAML and Path(path).exists():
        with open(path, "r", encoding="utf-8") as f:
            user_cfg = yaml.safe_load(f) or {}
        cfg = _deep_merge(cfg, user_cfg)
    return cfg''',
    r'''def load_config(path: str) -> dict:
    """加载配置。

    v1.21.31 [fix-36] YAML 解析失败时不抛异常：
      - 打详细警告（文件名 + 行号 + 常见原因）
      - 退回 DEFAULT_CONFIG
      - 打印如何禁用该文件的提示
    """
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    if not (HAS_YAML and Path(path).exists()):
        return cfg
    try:
        with open(path, "r", encoding="utf-8") as f:
            user_cfg = yaml.safe_load(f) or {}
    except yaml.YAMLError as e:
        # YAML 解析失败：打详细警告
        print(f"\n⚠️  配置文件解析失败：{path}")
        if hasattr(e, "problem_mark") and e.problem_mark:
            mark = e.problem_mark
            print(f"   位置：第 {mark.line + 1} 行，第 {mark.column + 1} 列")
        if hasattr(e, "problem") and e.problem:
            print(f"   问题：{e.problem}")
        print("\n   常见原因：")
        print("     1. 缩进不齐（子键缩进必须一致，通常用 2 或 4 空格）")
        print("     2. 顶层是列表/scalar（顶层必须是 mapping：key: value）")
        print("     3. 键后漏冒号（`output` 应为 `output:`）")
        print("     4. 同一个顶层 key 定义了两次")
        print("     5. Tab 和空格混用（YAML 只允许空格）")
        print(f"\n   已退回默认配置（{path} 被忽略）。")
        print(f"   想禁用该文件：删除或重命名为 {path}.bak\n")
        return cfg
    except Exception as e:
        print(f"\n⚠️  读取 {path} 失败：{type(e).__name__}: {e}")
        print("   已退回默认配置。\n")
        return cfg

    if not isinstance(user_cfg, dict):
        print(f"\n⚠️  {path} 顶层不是 mapping（应形如 `output:`）")
        print(f"   实际类型：{type(user_cfg).__name__}")
        print("   已退回默认配置。\n")
        return cfg

    cfg = _deep_merge(cfg, user_cfg)
    return cfg''',
))


# ============================================================
# 版本号 + docstring 更新
# ============================================================
def make_version_patches(old_ver: str, new_ver: str):
    patches = []

    old_header = (
        f'元 DGTF · v{old_ver}\n\n'
        f'v{old_ver} 相对 v1.21.29 的改动'
        f'（全参数开关 + 展示开关）：'
    )
    new_header = (
        f'元 DGTF · v{new_ver}\n\n'
        f'v{new_ver} 相对 v{old_ver} 的改动（鲁棒性修复）：\n'
        '\n'
        '  [fix-36] load_config 加 try/except：\n'
        '           YAML 解析失败时不抛异常，改打详细警告 + 退回默认配置。\n'
        '           附：错误行列信息 + 5 类常见原因提示 + 禁用方法。\n'
        '\n'
        f'v{old_ver} 相对 v1.21.29 的改动'
        f'（全参数开关 + 展示开关）：'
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
        print("用法: python bump_and_patch_131.py <源文件>")
        print("例如: python bump_and_patch_131.py 元DGTF-V1.21.30.py")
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
        print(f"\n请确认源文件是 元DGTF-V1.21.30 的原始未改动版本。")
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


if __name__ == "__main__":
    main()