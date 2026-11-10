#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bump_and_patch_120.py — 生成元DGTF v1.21.20，不覆盖源文件。

用法：
  python bump_and_patch_120.py 元DGTF-V1.21.19.py

行为：
  1. 读源文件（只读）
  2. 从 __version__ 检测旧版本 → patch+1 得到新版本
  3. 更新 __version__ 和头部 docstring
  4. 应用 3 条 fix（4 个补丁块）
  5. 输出到新文件（文件名里版本号自动替换）
  6. py_compile 校验；失败则删除新文件并报错
  7. 源文件不动

对应 v1.21.20 改动：
  fix-1 结构覆盖率改用 overlap coefficient（_similar 的 Jaccard 太严）
  fix-2 refinement 未捕获：prompt 明确再确认也要写 engagements
  fix-3 升级误报：对已 undecidable 的子问题不再打印「升级」
"""

import re
import sys
import py_compile
from pathlib import Path


# ============================================================
# 工具
# ============================================================
def bump_patch(ver: str) -> str:
    """'1.21.19' → '1.21.20'"""
    parts = ver.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"不认识的版本号格式: {ver!r}（期望 X.Y.Z）")
    parts[2] = str(int(parts[2]) + 1)
    return ".".join(parts)


def new_filename(src: Path, old_ver: str, new_ver: str) -> Path:
    """把文件名里的旧版本号替换为新版本号；没有则加后缀。"""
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


# ---------- fix-1（a）：新增 _overlap_coef ----------
PATCHES.append((
    "fix-1a 新增 _overlap_coef 辅助函数",
    r'''    return len(ka & kb) / max(len(ka), len(kb)) >= threshold


# ============================================================
# v1.19 主动悬置：生命周期
# ============================================================''',
    r'''    return len(ka & kb) / max(len(ka), len(kb)) >= threshold


def _overlap_coef(a: str, b: str, top_n: int = 8) -> float:
    """overlap coefficient：|A ∩ B| / min(|A|, |B|)。

    v1.21.20 [fix-1] 用于结构覆盖率匹配。
    比 _similar（Jaccard）对长短不均的句子更宽容：
      Jaccard = |A∩B| / |A∪B|，句子越长分母越大，相似度越低
      overlap = |A∩B| / min(|A|,|B|)，只看较短一方被覆盖多少
    """
    a = (a or "").strip()
    b = (b or "").strip()
    if not a or not b:
        return 0.0
    ka = _kw(a, top_n)
    kb = _kw(b, top_n)
    if not ka or not kb:
        return 0.0
    inter = len(ka & kb)
    if inter == 0:
        return 0.0
    return inter / min(len(ka), len(kb))


# ============================================================
# v1.19 主动悬置：生命周期
# ============================================================''',
))


# ---------- fix-1（b）：add_undecidable 改用 _overlap_coef ----------
PATCHES.append((
    "fix-1b add_undecidable 改用 overlap coefficient",
    r'''        # v1.21.19 [P1-2] 结构覆盖率
        aspects = self.undecidable_channel.get("und_aspects", [])
        if aspects:
            covered = sum(
                1 for asp in aspects
                if any(_similar(asp, sa, 0.6)
                       for sa in self.undecidable_channel["structural_amps"])
            )
            struct_cov = covered / len(aspects)
        else:
            struct_cov = 0.0''',
    r'''        # v1.21.20 [fix-1] 结构覆盖率：改用 overlap coefficient。
        #   _similar 是 Jaccard，对长短不均的句子太严，
        #   实际运行中 aspect 与 struct_amp 措辞不同即判为不匹配，
        #   导致覆盖率恒 0%。改用 |A∩B|/min(|A|,|B|)，阈值 0.3。
        aspects = self.undecidable_channel.get("und_aspects", [])
        if aspects:
            covered = sum(
                1 for asp in aspects
                if any(_overlap_coef(asp, sa) >= 0.3
                       for sa in self.undecidable_channel["structural_amps"])
            )
            struct_cov = covered / len(aspects)
        else:
            struct_cov = 0.0''',
))


# ---------- fix-2：refinement prompt ----------
PATCHES.append((
    "fix-2 refinement prompt 明确再确认也要写 engagements",
    r'''            "4. engagements：**至少推进一件**。写你这层真正处理的子问题（用 sub_id）。\n"
            "   depth（0.0-1.0）可选填：1.0=完整回答；0.7=回答了但还有未消化的；\n"
            "   0.4=只碰了一下。不填默认 1.0。对已 answered 子问题的再次推进，\n"
            "   depth 表示本次推进的增量。\n"
            "5. deferrals：暂缓的子问题。**必须给 revisit_condition**。\n"''',
    r'''            "4. engagements：**至少推进一件**。写你这层真正处理的子问题（用 sub_id）。\n"
            "   depth（0.0-1.0）可选填：1.0=完整回答；0.7=回答了但还有未消化的；\n"
            "   0.4=只碰了一下。不填默认 1.0。\n"
            "   ★ 对已 answered 子问题的再确认 / 深化 / 反转，也必须写进 engagements，\n"
            "     带 sub_id 和 depth 增量（如 0.1-0.3）。不要只在 view 正文里提——\n"
            "     正文里的再确认如果不进 engagements，系统看不到它，\n"
            "     覆盖率与 refinement 统计都会漏掉这部分工作。\n"
            "5. deferrals：暂缓的子问题。**必须给 revisit_condition**。\n"''',
))


# ---------- fix-3：升级误报过滤 ----------
PATCHES.append((
    "fix-3 打印升级时过滤已 undecidable 的子问题",
    r'''        for e in view.escalations:
            self.vp(f"   ⬆ 升级为不可判定：子问题[{e['sub_id']}]（{e['reason']}）")''',
    r'''        for e in view.escalations:
            # v1.21.20 [fix-3] 已是 undecidable 的子问题不打印「升级」
            #   否则 LLM 对已经不可判定的子问题再次写 escalations 时，
            #   日志会误报「升级」，但 update_deferrals 会跳过它，实际没升级。
            sq = sub_by_id.get(e['sub_id'])
            if sq is not None and sq.get("decidability") == "undecidable":
                self.vp(f"   · 子问题[{e['sub_id']}] 已是不可判定，"
                        f"跳过重复升级")
                continue
            self.vp(f"   ⬆ 升级为不可判定：子问题[{e['sub_id']}]（{e['reason']}）")''',
))


# ============================================================
# 版本号 + docstring 更新
# ============================================================
def make_version_patches(old_ver: str, new_ver: str):
    patches = []

    old_header = (
        f'元 DGTF · v{old_ver}\n\n'
        f'v{old_ver} 相对 v1.21.18 的改动（研究层 9 条优化）：'
    )
    new_header = (
        f'元 DGTF · v{new_ver}\n\n'
        f'v{new_ver} 相对 v{old_ver} 的改动（研究层 3 条 fix）：\n'
        '\n'
        '  [fix-1] 结构覆盖率改用 overlap coefficient\n'
        '          （_similar 的 Jaccard 对长短不均句子太严，导致恒 0%）\n'
        '  [fix-2] refinement 未捕获：prompt 明确\n'
        '          「再确认 / 深化 / 反转也要写 engagements」\n'
        '  [fix-3] 升级误报：对已 undecidable 的子问题不再打印「升级」\n'
        '\n'
        f'v{old_ver} 相对 v1.21.18 的改动（研究层 9 条优化）：'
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
        print("用法: python bump_and_patch_120.py <源文件>")
        print("例如: python bump_and_patch_120.py 元DGTF-V1.21.19.py")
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
        print("\n请确认源文件是 元DGTF-V1.21.19 的原始未改动版本。")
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
    print("  · '📘 不可判定结构覆盖率' 应出现非 0%（修复前恒 0%）")
    print("  · 若 LLM 对已回答子问题做再确认，'深入' 计数应 ≥ 1")
    print("  · 若 LLM 对已是 undecidable 的子问题再写 escalations，")
    print("    日志应显示 '· 子问题[X] 已是不可判定，跳过重复升级'")


if __name__ == "__main__":
    main()