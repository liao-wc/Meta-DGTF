#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bump_and_patch_123.py — 生成元DGTF v1.21.23，不覆盖源文件。

用法：
  python bump_and_patch_123.py 元DGTF-V1.21.22.py

对应 v1.21.23 改动：
  fix-13 _he 返回前，把 undecidable_product.structural_amps
         镜像到顶层 amps（修复"日志说 & 0 条但 view 里有结构"的矛盾）
  fix-14 停止理由措辞由 fix-13 自动达成（不单独改代码）
  fix-15 _he 的 prompt D 段说明 amp 与 structural_amps 的关系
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


# ---------- fix-13：_he 镜像 undecidable_product.structural_amps 到顶层 amps ----------
PATCHES.append((
    "fix-13 _he 镜像 undecidable_product.structural_amps 到顶层 amps",
    r'''            extra = {
                "decidable_product": dec_norm,
                "undecidable_product": und_norm,
                "distance_to_question": max(0.0, min(1.0, d2q)),
                "covered_aspects": [str(x)[:120]
                                    for x in (data.get("covered_aspects") or [])][:5],
                "uncovered_aspects": [str(x)[:120]
                                      for x in (data.get("uncovered_aspects") or [])][:5],
            }

        return amps, threads, meta, extra''',
    r'''            extra = {
                "decidable_product": dec_norm,
                "undecidable_product": und_norm,
                "distance_to_question": max(0.0, min(1.0, d2q)),
                "covered_aspects": [str(x)[:120]
                                    for x in (data.get("covered_aspects") or [])][:5],
                "uncovered_aspects": [str(x)[:120]
                                      for x in (data.get("uncovered_aspects") or [])][:5],
            }

            # v1.21.23 [fix-13] 把 undecidable_product.structural_amps
            #   镜像到顶层 amps。原因：LLM 常把结构只写进通道内，
            #   顶层 amp 为空，导致日志"& 0 条"与 view 里 N 条结构矛盾。
            #   用 _similar 去重：若 LLM 两边都填，不重复计入。
            #   type 取 "structural"：不可判定结构是撞出来的结构性不可通约，
            #   不是本体论命题本身。
            _n_mirror = 0
            for sa in und_norm.get("structural_amps", []):
                desc = str(sa).strip()
                if not desc or len(desc) < 5:
                    continue
                if any(_similar(desc, a.get("desc", ""), 0.85)
                       for a in amps):
                    continue
                amps.append({
                    "desc": desc[:200],
                    "type": "structural",
                    "source": self.entry,
                    "polarity": "?",
                })
                _n_mirror += 1
            if _n_mirror > 0:
                self.vp(f"   ↳ 不可判定通道结构镜像到顶层 amp："
                        f"+{_n_mirror} 条（共 {len(amps)} 条）")
                # 对新增的镜像项也打印一遍，保持日志完整
                for a in amps[-_n_mirror:]:
                    self.vp(f"   & [{AMP_TYPES[a['type']]}] {a['desc']}")

        return amps, threads, meta, extra''',
))


# ---------- fix-15：_he 的 prompt D 段说明 ----------
PATCHES.append((
    "fix-15 _he 的 prompt D 段说明 amp 与 structural_amps 关系",
    r'''                "【D. & 印记】从 ing 中提炼 2-4 条本层新产生的结构性 &\n"
                "【E. 悬空线头】0-3 条\n"
                "【F. 元反思】0-2 条\n"''',
    r'''                "【D. & 印记】从 ing 中提炼 2-4 条本层新产生的结构性 &\n"
                "   顶层 amp 是全域结构，undecidable_product.structural_amps\n"
                "   是不可判定通道内的结构。两者不互斥：\n"
                "   既属于全域又属于不可判定通道的结构，两边都可填——\n"
                "   系统会按 _similar 去重，不会重复计入。\n"
                "   若只在一处填，系统会自动镜像到另一边。\n"
                "【E. 悬空线头】0-3 条\n"
                "【F. 元反思】0-2 条\n"''',
))


# ============================================================
# 版本号 + docstring 更新
# ============================================================
def make_version_patches(old_ver: str, new_ver: str):
    patches = []

    old_header = (
        f'元 DGTF · v{old_ver}\n\n'
        f'v{old_ver} 相对 v1.21.21 的改动'
        f'（研究层 5 条 fix，从诚实原则出发）：'
    )
    new_header = (
        f'元 DGTF · v{new_ver}\n\n'
        f'v{new_ver} 相对 v{old_ver} 的改动（研究层 1 条核心 fix）：\n'
        '\n'
        '  [fix-13] _he 返回前把 undecidable_product.structural_amps\n'
        '           镜像到顶层 amps。修复"日志说 & 0 条但 view 里\n'
        '           有 4-7 条结构"的矛盾。用 _similar 去重，\n'
        '           type 取 "structural"。\n'
        '  [fix-14] 停止理由措辞——由 fix-13 自动达成，不单独改代码。\n'
        '           fix-13 生效后 new_amps 会含真实结构，\n'
        '           "连续 N 轮无新 &"的计数反映真实情况。\n'
        '  [fix-15] _he 的 prompt D 段说明 amp 与 structural_amps 的关系：\n'
        '           两者不互斥，只填一处时系统自动镜像。\n'
        '\n'
        f'v{old_ver} 相对 v1.21.21 的改动'
        f'（研究层 5 条 fix，从诚实原则出发）：'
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
        print("用法: python bump_and_patch_123.py <源文件>")
        print("例如: python bump_and_patch_123.py 元DGTF-V1.21.22.py")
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
        print("\n请确认源文件是 元DGTF-V1.21.22 的原始未改动版本。")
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
    print("  · 日志出现 '↳ 不可判定通道结构镜像到顶层 amp：+N 条'")
    print("  · 顶层的 '& [结构性] ...' 行不再为空")
    print("  · '📋 池极性快照' 里出现 & 条目")
    print("  · 跨圈合并 '& N 条' 的 N > 0（与 view 里的结构数一致）")
    print("  · '连续 2 轮无新 &' 的计数现在反映真实结构")


if __name__ == "__main__":
    main()