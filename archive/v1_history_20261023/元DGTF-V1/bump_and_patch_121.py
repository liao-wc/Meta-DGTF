#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bump_and_patch_121.py — 生成元DGTF v1.21.21，不覆盖源文件。

用法：
  python bump_and_patch_121.py 元DGTF-V1.21.20.py

对应 v1.21.21 改动：
  fix-4 收敛判定用 max(cov_before, cov)
  fix-5 _he 的 prompt 补上 und_aspects
  fix-6 engagements 语义放宽为"本圈触及的所有子问题"
  fix-7 prompt 明确：已 undecidable 的子问题不要再写 escalations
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


# ---------- fix-4：收敛判定用 max(cov_before, cov) ----------
PATCHES.append((
    "fix-4 收敛判定用 max(cov_before, cov)",
    r'''                        # v1.21.17 [fixes19-A] 用 cov_before 判收敛
                        if cov_before is not None:
                            answered = sum(
                                1 for s in self.pools["1"].sub_questions
                                if s.get("decidability") == "decidable"
                                and s.get("status") == "answered")
                            self.dec_tracker.update_decidable(cov_before, answered)
                            if (cov_before >= 0.7
                                    and not self.dec_tracker.converged):
                                self.dec_tracker.mark_converged(layer_no)
                                self.vp(f"   📗 可判定通道收敛（第 {layer_no} 圈）")''',
    r'''                        # v1.21.21 [fix-4] 用 max(cov_before, cov) 判收敛：
                        #   cov_before 是升级前值，cov 是升级后值。
                        #   升级会让 decidable 子问题减少 → cov 下降，
                        #   本圈推进会让 cov 上升。取 max 兼顾两端，
                        #   避免"本圈已达 100% 但 cov_before<0.7 不触发收敛"。
                        if cov_before is not None:
                            answered = sum(
                                1 for s in self.pools["1"].sub_questions
                                if s.get("decidability") == "decidable"
                                and s.get("status") == "answered")
                            effective_cov = max(
                                cov_before,
                                cov if cov is not None else 0.0)
                            self.dec_tracker.update_decidable(
                                effective_cov, answered)
                            if (effective_cov >= 0.7
                                    and not self.dec_tracker.converged):
                                self.dec_tracker.mark_converged(layer_no)
                                self.vp(f"   📗 可判定通道收敛"
                                        f"（第 {layer_no} 圈，"
                                        f"cov={effective_cov:.0%}）")''',
))


# ---------- fix-5：_he 的 prompt 补上 und_aspects ----------
PATCHES.append((
    "fix-5a _he 计算 und_aspects_text",
    r'''        is_research = (self.entry == "1")
        # v1.21 [P0-2] 研究层走双通道 schema
        if is_research:
            dec_subs = [s for s in pool.sub_questions
                        if s.get("decidability") in ("decidable", "partial")]
            und_subs = [s for s in pool.sub_questions
                        if s.get("decidability") == "undecidable"]
            dec_text = "\n".join(
                f"- {s['id']}. {s['question']}"
                for s in dec_subs) or "（无）"
            und_text = "\n".join(
                f"- {s['id']}. {s['question']}"
                for s in und_subs) or "（无）"''',
    r'''        is_research = (self.entry == "1")
        # v1.21 [P0-2] 研究层走双通道 schema
        if is_research:
            dec_subs = [s for s in pool.sub_questions
                        if s.get("decidability") in ("decidable", "partial")]
            und_subs = [s for s in pool.sub_questions
                        if s.get("decidability") == "undecidable"]
            dec_text = "\n".join(
                f"- {s['id']}. {s['question']}"
                for s in dec_subs) or "（无）"
            und_text = "\n".join(
                f"- {s['id']}. {s['question']}"
                for s in und_subs) or "（无）"
            # v1.21.21 [fix-5] 从 decidability_result 取 und_aspects
            #   作为 structural_amps 的覆盖目标，让结构覆盖率有意义
            und_aspects_list = []
            if self.decidability_result:
                und_aspects_list = self.decidability_result.get(
                    "undecidable_aspects", []) or []
            und_aspects_text = "\n".join(
                f"- {a}" for a in und_aspects_list) or "（无）"''',
))


PATCHES.append((
    "fix-5b _he 的 system prompt 加 und_aspects 覆盖要求",
    r'''                "【B. undecidable_product 要求】\n"
                "  - why_undecidable：为什么这个子问题不可判定\n"
                "  - structural_amps：结构性 & 印记（至少 2 条）\n"''',
    r'''                "【B. undecidable_product 要求】\n"
                "  - why_undecidable：为什么这个子问题不可判定\n"
                "  - structural_amps：结构性 & 印记（至少 2 条），\n"
                "    且**至少涉及下方【评估阶段的不可判定方面】中的一项**——\n"
                "    这是研究层不可判定通道与评估阶段对齐的锚。\n"
                "    若确实无法涉及任何一项，说明你的结构偏离了评估方向，\n"
                "    请重新审视 ing 输出。\n"''',
))


PATCHES.append((
    "fix-5c _he 的 user prompt 加 und_aspects_text",
    r'''            user = (
                f"【ing 输出】\n{collision}\n\n"
                f"【★ 本层必须回答的可判定子问题】\n{dec_text}\n\n"
                f"【★ 本层必须揭示结构的不可判定子问题】\n{und_text}\n\n"
                f"【属性≠位置的 & 候选】\n{amp_hint}\n\n"
                f"【已存在的 & 与线头】\n{existing}"
            )''',
    r'''            user = (
                f"【ing 输出】\n{collision}\n\n"
                f"【★ 本层必须回答的可判定子问题】\n{dec_text}\n\n"
                f"【★ 本层必须揭示结构的不可判定子问题】\n{und_text}\n\n"
                f"【★ 评估阶段的不可判定方面（structural_amps "
                f"至少涉及其中一项）】\n{und_aspects_text}\n\n"
                f"【属性≠位置的 & 候选】\n{amp_hint}\n\n"
                f"【已存在的 & 与线头】\n{existing}"
            )''',
))


# ---------- fix-6：engagements 语义放宽 ----------
PATCHES.append((
    "fix-6 engagements 语义放宽为'本圈触及的所有子问题'",
    r'''            "4. engagements：**至少推进一件**。写你这层真正处理的子问题（用 sub_id）。\n"
            "   depth（0.0-1.0）可选填：1.0=完整回答；0.7=回答了但还有未消化的；\n"
            "   0.4=只碰了一下。不填默认 1.0。\n"
            "   ★ 对已 answered 子问题的再确认 / 深化 / 反转，也必须写进 engagements，\n"
            "     带 sub_id 和 depth 增量（如 0.1-0.3）。不要只在 view 正文里提——\n"
            "     正文里的再确认如果不进 engagements，系统看不到它，\n"
            "     覆盖率与 refinement 统计都会漏掉这部分工作。\n"
            "5. deferrals：暂缓的子问题。**必须给 revisit_condition**。\n"''',
    r'''            "4. engagements：写**本圈真正触及的每一个子问题**（用 sub_id）。\n"
            "   不只是首次回答——你对已回答子问题的再确认、深化、反转，\n"
            "   也都要写进来。系统会按子问题当前状态自动区分：\n"
            "     首次触及 → answered；再次触及 → refinement。\n"
            "   若本圈碰了 3 个子问题，就写 3 条 engagements。\n"
            "   depth（0.0-1.0）可选填：1.0=完整回答；0.7=回答了但还有未消化的；\n"
            "   0.4=只碰了一下。不填默认 1.0。再次触及时 depth 表示本次增量。\n"
            "   ★ 不要因为'已经在 view 正文里说了'就省略 engagements——\n"
            "     正文是给用户读的，engagements 是给系统读的，两条通道。\n"
            "     缺 engagements 时，系统看不到你的工作，\n"
            "     覆盖率与 refinement 统计都会漏掉这部分。\n"
            "5. deferrals：暂缓的子问题。**必须给 revisit_condition**。\n"''',
))


# ---------- fix-7：escalations prompt 明确禁止 ----------
PATCHES.append((
    "fix-7 escalations prompt 明确禁止对已 undecidable 的子问题再写",
    r'''            "7. escalations：如果发现某个子问题**其实不可判定**，写在这里。\n"''',
    r'''            "7. escalations：只写\"本圈发现它其实不可判定\"的子问题。\n"
            "   ★ 已经是 undecidable 的子问题**不要再写**——系统会跳过并打日志。\n"''',
))


# ============================================================
# 版本号 + docstring 更新
# ============================================================
def make_version_patches(old_ver: str, new_ver: str):
    patches = []

    old_header = (
        f'元 DGTF · v{old_ver}\n\n'
        f'v{old_ver} 相对 v1.21.19 的改动（研究层 3 条 fix）：'
    )
    new_header = (
        f'元 DGTF · v{new_ver}\n\n'
        f'v{new_ver} 相对 v{old_ver} 的改动（研究层 4 条 fix）：\n'
        '\n'
        '  [fix-4] 收敛判定用 max(cov_before, cov)\n'
        '          （cov_before 单独用会让收敛慢一拍）\n'
        '  [fix-5] _he 的 prompt 补上 und_aspects，\n'
        '          要求 structural_amps 至少涉及其中一项\n'
        '  [fix-6] engagements 语义放宽为"本圈触及的所有子问题"，\n'
        '          prompt 明确禁止省略\n'
        '  [fix-7] prompt 明确：已 undecidable 的子问题不要再写 escalations\n'
        '\n'
        f'v{old_ver} 相对 v1.21.19 的改动（研究层 3 条 fix）：'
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
        print("用法: python bump_and_patch_121.py <源文件>")
        print("例如: python bump_and_patch_121.py 元DGTF-V1.21.20.py")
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
        print("\n请确认源文件是 元DGTF-V1.21.20 的原始未改动版本。")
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
    print("  · 若第 2 圈 cov 达到 100%，应出现 "
          "'📗 可判定通道收敛（第 2 圈，cov=100%）'")
    print("  · 停止理由应包含 ' + 研究层双通道均收敛'")
    print("  · 结构覆盖率应出现非 0%（fix-5 生效）")
    print("  · '深入' 计数应 ≥ 1（若 LLM 对已回答子问题做再确认，fix-6）")
    print("  · 日志中不再出现重复的 '· 子问题[X] 已是不可判定，跳过重复升级'"
          "（fix-7 生效）")


if __name__ == "__main__":
    main()