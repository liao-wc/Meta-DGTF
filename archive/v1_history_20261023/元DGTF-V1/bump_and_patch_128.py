#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bump_and_patch_128.py — 生成元DGTF v1.21.28，不覆盖源文件。

用法：
  python bump_and_patch_128.py 元DGTF-V1.21.27.py

对应 v1.21.28 改动（三改合一）：
  fix-27 structure_saturation_every_n 从 3 降到 2
  fix-28 对偶判断降级重试时，候选切成两半各跑一次
  fix-29 全局 decidability_result 注入所有层的 DGTF
  fix-30 新增 _decidability_block()，加到各层关键 prompt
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


# ---------- fix-27：structure_saturation_every_n 3 → 2 ----------
PATCHES.append((
    "fix-27 structure_saturation_every_n 3 → 2",
    r'''        "structure_saturation_enabled": True,
        "structure_saturation_every_n": 3,''',
    r'''        "structure_saturation_enabled": True,
        # v1.21.28 [fix-27] 3 → 2：更早触发结构饱和度检查。
        #   原来 3 圈才查一次，可能多跑一轮才停。
        #   改为 2 圈：第 2 圈就能判"是否引入新维度"。
        "structure_saturation_every_n": 2,''',
))


# ---------- fix-28：对偶判断降级重试候选减半 ----------
PATCHES.append((
    "fix-28 对偶判断降级重试候选减半",
    r'''        if hit < n * 0.5:
            logger.warning("对偶判断命中 %d/%d，降级重试", hit, n)
            try:
                raw2 = self.llm.call(system, user, 0.3, 3000, json_mode=True)
                jmap2 = self._extract_judgments(self.llm.parse_json(raw2) or {})
                hit2 = sum(1 for i in range(1, n + 1) if i in jmap2)
                if hit2 > hit:
                    jmap, hit = jmap2, hit2
            except Exception as e:
                logger.warning("对偶判断重试失败: %s", e)''',
    r'''        if hit < n * 0.5:
            logger.warning("对偶判断命中 %d/%d，降级重试（候选减半）", hit, n)
            # v1.21.28 [fix-28] 降级重试时把候选切成两半，各跑一次：
            #   原 n 太多时 LLM 可能注意力分散，减半后更集中。
            n2 = max(1, n // 2)
            sub_text = "\n".join(
                f"{i+1}. [{c.kind}] {c.desc}"
                for i, c in enumerate(candidates[:n2]))
            sub_user = (
                f"【处境】\n{self._judge_context(inp, anchor)}"
                f"\n\n【候选列表（前 {n2} 条）】\n{sub_text}"
            )
            try:
                raw2 = self.llm.call(system, sub_user, 0.3, 3000,
                                      json_mode=True)
                jmap2 = self._extract_judgments(self.llm.parse_json(raw2) or {})
                for k, v in jmap2.items():
                    if 1 <= k <= n2:
                        jmap[k] = v
                # 后半
                if n > n2:
                    rest = candidates[n2:]
                    rest_text = "\n".join(
                        f"{i+1}. [{c.kind}] {c.desc}"
                        for i, c in enumerate(rest))
                    rest_user = (
                        f"【处境】\n{self._judge_context(inp, anchor)}"
                        f"\n\n【候选列表（后半 {len(rest)} 条）】\n{rest_text}"
                    )
                    try:
                        raw3 = self.llm.call(system, rest_user, 0.3, 3000,
                                              json_mode=True)
                        jmap3 = self._extract_judgments(
                            self.llm.parse_json(raw3) or {})
                        for k, v in jmap3.items():
                            if 1 <= k <= len(rest):
                                jmap[n2 + k] = v
                    except Exception as e:
                        logger.warning("对偶判断后半重试失败: %s", e)
                hit = sum(1 for i in range(1, n + 1) if i in jmap)
                logger.info("降级重试后命中 %d/%d", hit, n)
            except Exception as e:
                logger.warning("对偶判断重试失败: %s", e)''',
))


# ---------- fix-29：全局判据注入所有层的 DGTF ----------
PATCHES.append((
    "fix-29 全局判据注入所有层的 DGTF",
    r'''                dg = DGTF(entry, self.llm, self.config)
                dg.decidability_result = self.decidability_result
                view = dg.run(make_inp(seeds, role, layer_no), pool)
                if entry == "1":
                    view.errors = list(view.errors)''',
    r'''                dg = DGTF(entry, self.llm, self.config)
                # v1.21.28 [fix-29] 全局判据注入所有层：
                #   修行层跑时合成还没发生，用外部评估结果（ext_res）；
                #   其他层用合成后的结果（self.decidability_result）。
                if entry == "0" and use_pool:
                    dg.decidability_result = ext_res or {}
                else:
                    dg.decidability_result = self.decidability_result
                view = dg.run(make_inp(seeds, role, layer_no), pool)
                if entry == "1":
                    view.errors = list(view.errors)''',
))


# ---------- fix-30a：DGTF 新增 _decidability_block ----------
PATCHES.append((
    "fix-30a DGTF 新增 _decidability_block",
    r'''    def _self_block(self) -> str:
        if not self.use_self or not self.self_memory:
            return ""
        return (
            "\n【你上一次是谁】（这是记忆，不是要求，也不要模仿它的腔调）\n"
            f"{self.self_memory}\n"
        )''',
    r'''    def _self_block(self) -> str:
        if not self.use_self or not self.self_memory:
            return ""
        return (
            "\n【你上一次是谁】（这是记忆，不是要求，也不要模仿它的腔调）\n"
            f"{self.self_memory}\n"
        )

    def _decidability_block(self) -> str:
        """v1.21.28 [fix-30] 全局可判定性评估块。

        从 self.decidability_result 提取前置信息，供本层展开/判断时参考。
        若为空或状态为空，返回空字符串。
        """
        if not self.decidability_result:
            return ""
        status = str(self.decidability_result.get("decidability", "")).strip()
        reason = str(self.decidability_result.get("reason", "")).strip()
        if not status and not reason:
            return ""
        lines = [
            "",
            "【全局可判定性评估（前置）】",
            f"  状态：{status or '（未标）'}",
        ]
        if reason:
            lines.append(f"  理由：{reason[:120]}")
        dec_aspects = self.decidability_result.get(
            "decidable_aspects", [])[:3]
        if dec_aspects:
            lines.append("  可判定方向：")
            for a in dec_aspects:
                lines.append(f"    - {str(a)[:80]}")
        und_aspects = self.decidability_result.get(
            "undecidable_aspects", [])[:3]
        if und_aspects:
            lines.append("  不可判定方向：")
            for a in und_aspects:
                lines.append(f"    - {str(a)[:80]}")
        lines.append(
            "  这是本层展开/判断的前置信息，供你参考：\n"
            "  不可判定方向上的候选，允许更多悬置、更多 both、更多未生；\n"
            "  可判定方向上的候选，尽量给出明确的 0/1 判断。"
        )
        return "\n".join(lines)''',
))


# ---------- fix-30b：_expand_from_question 加 decidability block ----------
PATCHES.append((
    "fix-30b _expand_from_question 加 decidability block",
    r'''            user = (
                f"【原始问题】\n{question}\n\n"
                f"【锚点重述】\n{anchor}\n"
                f"{self._role_text(role, round_no)}\n\n"
                f"【上一圈没带走的自问】\n{seed_text}\n\n"
                f"【池】\n{pool_text}"
            )''',
    r'''            dec_block = self._decidability_block()
            user = (
                f"【原始问题】\n{question}\n\n"
                f"【锚点重述】\n{anchor}\n"
                f"{self._role_text(role, round_no)}\n"
                f"{dec_block}\n\n"
                f"【上一圈没带走的自问】\n{seed_text}\n\n"
                f"【池】\n{pool_text}"
            )''',
))


# ---------- fix-30c：_expand_from_views 加 decidability block ----------
PATCHES.append((
    "fix-30c _expand_from_views 加 decidability block",
    r'''            user = (
                f"{anchor_block}\n"
                f"{self._role_text(role, round_no)}\n\n"
                f"【上游的 view · 同一问题下的各自显形】\n{views_text}\n\n"
                f"【上一圈没带走的自问】\n{seed_text}\n"
                f"{q_block}"
                f"{up_block}"
                f"{ctx_block}\n\n【本层的池】\n{pool_text}"
            )''',
    r'''            dec_block = self._decidability_block()
            user = (
                f"{anchor_block}\n"
                f"{self._role_text(role, round_no)}\n"
                f"{dec_block}\n\n"
                f"【上游的 view · 同一问题下的各自显形】\n{views_text}\n\n"
                f"【上一圈没带走的自问】\n{seed_text}\n"
                f"{q_block}"
                f"{up_block}"
                f"{ctx_block}\n\n【本层的池】\n{pool_text}"
            )''',
))


# ---------- fix-30d：_dual_judge 加 decidability block ----------
PATCHES.append((
    "fix-30d _dual_judge 加 decidability block",
    r'''        user = (f"【处境】\n{self._judge_context(inp, anchor)}"
                f"\n\n【候选列表】\n{cand_text}")''',
    r'''        dec_block = self._decidability_block()
        user = (f"【处境】\n{self._judge_context(inp, anchor)}"
                f"\n{dec_block}\n"
                f"\n【候选列表】\n{cand_text}")''',
))


# ============================================================
# 版本号 + docstring 更新
# ============================================================
def make_version_patches(old_ver: str, new_ver: str):
    patches = []

    # v1.21.27 的头部 docstring 第一段是：
    #   元 DGTF · v1.21.27
    #
    #   v1.21.27 相对 v1.21.26 的改动（单参数调整）：
    old_header = (
        f'元 DGTF · v{old_ver}\n\n'
        f'v{old_ver} 相对 v1.21.26 的改动（单参数调整）：'
    )
    new_header = (
        f'元 DGTF · v{new_ver}\n\n'
        f'v{new_ver} 相对 v{old_ver} 的改动（三改合一）：\n'
        '\n'
        '  [fix-27] structure_saturation_every_n 从 3 降到 2：\n'
        '           更早触发结构饱和度检查。\n'
        '  [fix-28] 对偶判断降级重试时，候选切成两半各跑一次：\n'
        '           原 n 太多时 LLM 可能注意力分散，减半后更集中。\n'
        '  [fix-29] 全局 decidability_result 注入所有层的 DGTF：\n'
        '           修行层用外部评估（ext_res），其他层用合成后结果。\n'
        '  [fix-30] 新增 _decidability_block()，把全局判据加到\n'
        '           展开（question/views）和对偶判断的 prompt 里。\n'
        '\n'
        f'v{old_ver} 相对 v1.21.26 的改动（单参数调整）：'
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
        print("用法: python bump_and_patch_128.py <源文件>")
        print("例如: python bump_and_patch_128.py 元DGTF-V1.21.27.py")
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
        print(f"\n请确认源文件是 元DGTF-V1.21.27 的原始未改动版本。")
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
    print("\n冒烟测试观察点（route=0,1，rounds=12）：")
    print("  · 修行层第 2 圈出现 '🧭 结构饱和度判断'（fix-27）")
    print("  · 若对偶判断失败，日志出现 '降级重试（候选减半）'（fix-28）")
    print("  · 每层展开的 user prompt 里出现 '【全局可判定性评估（前置）】'（fix-29/30）")
    print("  · 修行层看到的 decidability 是外部评估结果")
    print("  · 研究/对撞/元层看到的是池+外部合成结果")


if __name__ == "__main__":
    main()