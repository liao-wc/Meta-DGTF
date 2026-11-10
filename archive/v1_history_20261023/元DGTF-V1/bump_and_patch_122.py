#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bump_and_patch_122.py — 生成元DGTF v1.21.22，不覆盖源文件。

用法：
  python bump_and_patch_122.py 元DGTF-V1.21.21.py

对应 v1.21.22 改动（从诚实原则出发）：
  fix-8  _he 的 prompt 弱化 und_aspects 约束，明确禁止复述
  fix-9  延迟打印：区分"意图"与"实际状态"
  fix-10 schema 分 structural_amps / aligned_amps，覆盖率只算前者
  fix-11 日志和渲染里同时列出独立结构、对齐结构
  fix-12 _he 的 prompt 要求"有 & 就至少 1 条，没有就明确说未生"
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


# ---------- fix-8 + fix-12：_he 的 system prompt B 段 ----------
PATCHES.append((
    "fix-8/12 _he 的 system prompt B 段",
    r'''                "【B. undecidable_product 要求】\n"
                "  - why_undecidable：为什么这个子问题不可判定\n"
                "  - structural_amps：结构性 & 印记（至少 2 条），\n"
                "    且**至少涉及下方【评估阶段的不可判定方面】中的一项**——\n"
                "    这是研究层不可判定通道与评估阶段对齐的锚。\n"
                "    若确实无法涉及任何一项，说明你的结构偏离了评估方向，\n"
                "    请重新审视 ing 输出。\n"
                "  - clarity：对不可判定结构的揭示清晰度（0-1）\n"
                "  - distance：距离完整揭示全部不可判定结构还有多远（0-1）\n"''',
    r'''                "【B. undecidable_product 要求】\n"
                "  - why_undecidable：为什么这个子问题不可判定\n"
                "  - structural_amps：从 ing 输出里**独立**提炼的结构性 & 印记，\n"
                "    用自己的语言，**不得直接复述下方 und_aspects 的原话**。\n"
                "    有 & 就至少写 1 条；确实没有新的不可通约处，\n"
                "    返回空数组，并在 why_undecidable 里说明为何此处未生。\n"
                "    ★ DGTF 允许未生。硬凑比空数组更糟。\n"
                "  - aligned_amps：如果你确实发现某条结构**正好对应**\n"
                "    下方【评估阶段的不可判定方面】中的某一项，写在这里。\n"
                "    这是两套独立产物的对账，不是必须凑齐的清单——\n"
                "    对不上就留空，对得上才写。\n"
                "    ★ 合法的空数组比硬凑更受尊重。\n"
                "  - clarity：对不可判定结构的揭示清晰度（0-1）\n"
                "  - distance：距离完整揭示全部不可判定结构还有多远（0-1）\n"''',
))


# ---------- fix-10：_he 的 system prompt schema ----------
PATCHES.append((
    "fix-10 _he 的 system prompt schema 加 aligned_amps",
    r'''                '  "undecidable_product": {\n'
                '    "why_undecidable": "...",\n'
                '    "structural_amps": ["..."],\n'
                '    "clarity": 0.0-1.0,\n'
                '    "distance": 0.0-1.0\n'
                "  },\n"''',
    r'''                '  "undecidable_product": {\n'
                '    "why_undecidable": "...",\n'
                '    "structural_amps": ["..."],\n'
                '    "aligned_amps": ["..."],\n'
                '    "clarity": 0.0-1.0,\n'
                '    "distance": 0.0-1.0\n'
                "  },\n"''',
))


# ---------- fix-8：_he 的 user prompt und_aspects 段 ----------
PATCHES.append((
    "fix-8 _he 的 user prompt und_aspects 段弱化约束",
    r'''            user = (
                f"【ing 输出】\n{collision}\n\n"
                f"【★ 本层必须回答的可判定子问题】\n{dec_text}\n\n"
                f"【★ 本层必须揭示结构的不可判定子问题】\n{und_text}\n\n"
                f"【★ 评估阶段的不可判定方面（structural_amps "
                f"至少涉及其中一项）】\n{und_aspects_text}\n\n"
                f"【属性≠位置的 & 候选】\n{amp_hint}\n\n"
                f"【已存在的 & 与线头】\n{existing}"
            )''',
    r'''            user = (
                f"【ing 输出】\n{collision}\n\n"
                f"【★ 本层必须回答的可判定子问题】\n{dec_text}\n\n"
                f"【★ 本层必须揭示结构的不可判定子问题】\n{und_text}\n\n"
                f"【评估阶段的不可判定方面（供参考，不强制对齐；\n"
                f"  若你的结构正好对应其中某一项，写进 aligned_amps）】\n"
                f"{und_aspects_text}\n\n"
                f"【属性≠位置的 & 候选】\n{amp_hint}\n\n"
                f"【已存在的 & 与线头】\n{existing}"
            )''',
))


# ---------- fix-10：_he 的 und_norm 加 aligned_amps ----------
PATCHES.append((
    "fix-10 _he 的 und_norm 加 aligned_amps",
    r'''            und = data.get("undecidable_product") or {}
            if not isinstance(und, dict):
                und = {}
            und_norm = {
                "why_undecidable": str(und.get("why_undecidable", ""))[:300],
                "structural_amps": [str(s)[:200]
                                    for s in (und.get("structural_amps") or [])][:5],
                "clarity": 0.0,
                "distance": 1.0,
            }''',
    r'''            und = data.get("undecidable_product") or {}
            if not isinstance(und, dict):
                und = {}
            und_norm = {
                "why_undecidable": str(und.get("why_undecidable", ""))[:300],
                "structural_amps": [str(s)[:200]
                                    for s in (und.get("structural_amps") or [])][:5],
                # v1.21.22 [fix-10] aligned_amps 单独收集，不参与覆盖率
                "aligned_amps": [str(s)[:200]
                                 for s in (und.get("aligned_amps") or [])][:5],
                "clarity": 0.0,
                "distance": 1.0,
            }''',
))


# ---------- fix-10：Pool.add_undecidable 处理 aligned_amps ----------
PATCHES.append((
    "fix-10 Pool.add_undecidable 处理 aligned_amps + last_struct_hit",
    r'''        if not self.undecidable_channel:
            self.undecidable_channel = {
                "structural_amps": [], "clarity_history": [],
                "last_clarity": 0.0,
                # v1.21.19 [P1-2]
                "und_aspects": [], "struct_coverage_history": [],
                "last_struct_coverage": 0.0,
            }
        # v1.21.19 [P1-2] 首次拿到 aspects 时写入
        if und_aspects and not self.undecidable_channel.get("und_aspects"):
            self.undecidable_channel["und_aspects"] = [
                str(x)[:120] for x in und_aspects if str(x).strip()
            ]
        clarity = 0.0
        try:
            clarity = float(product.get("clarity", 0.0))
        except (TypeError, ValueError):
            clarity = 0.0
        clarity = max(0.0, min(1.0, clarity))
        self.undecidable_channel["clarity_history"].append(clarity)
        self.undecidable_channel["last_clarity"] = clarity
        for sa in (product.get("structural_amps") or []):
            s = str(sa).strip()
            if s and not any(_similar(s, x, 0.85)
                             for x in self.undecidable_channel["structural_amps"]):
                self.undecidable_channel["structural_amps"].append(s[:200])
        # v1.21.20 [fix-1] 结构覆盖率：改用 overlap coefficient。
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
            struct_cov = 0.0
        self.undecidable_channel["struct_coverage_history"].append(struct_cov)
        self.undecidable_channel["last_struct_coverage"] = struct_cov''',
    r'''        if not self.undecidable_channel:
            self.undecidable_channel = {
                "structural_amps": [], "clarity_history": [],
                "last_clarity": 0.0,
                # v1.21.19 [P1-2]
                "und_aspects": [], "struct_coverage_history": [],
                "last_struct_coverage": 0.0,
                # v1.21.22 [fix-10] aligned_amps 与命中数
                "aligned_amps": [], "last_struct_hit": 0,
            }
        # v1.21.19 [P1-2] 首次拿到 aspects 时写入
        if und_aspects and not self.undecidable_channel.get("und_aspects"):
            self.undecidable_channel["und_aspects"] = [
                str(x)[:120] for x in und_aspects if str(x).strip()
            ]
        clarity = 0.0
        try:
            clarity = float(product.get("clarity", 0.0))
        except (TypeError, ValueError):
            clarity = 0.0
        clarity = max(0.0, min(1.0, clarity))
        self.undecidable_channel["clarity_history"].append(clarity)
        self.undecidable_channel["last_clarity"] = clarity
        # structural_amps：独立提炼的
        for sa in (product.get("structural_amps") or []):
            s = str(sa).strip()
            if s and not any(_similar(s, x, 0.85)
                             for x in self.undecidable_channel["structural_amps"]):
                self.undecidable_channel["structural_amps"].append(s[:200])
        # v1.21.22 [fix-10] aligned_amps：为对齐 und_aspects 专门写的，单独累积
        for sa in (product.get("aligned_amps") or []):
            s = str(sa).strip()
            if s and not any(_similar(s, x, 0.85)
                             for x in self.undecidable_channel["aligned_amps"]):
                self.undecidable_channel["aligned_amps"].append(s[:200])
        # v1.21.20 [fix-1] 结构覆盖率：只算 independent structural_amps
        #   对 und_aspects 的命中。aligned_amps 不参与（避免"照抄"计入）。
        aspects = self.undecidable_channel.get("und_aspects", [])
        if aspects:
            covered = sum(
                1 for asp in aspects
                if any(_overlap_coef(asp, sa) >= 0.3
                       for sa in self.undecidable_channel["structural_amps"])
            )
            struct_cov = covered / len(aspects)
            self.undecidable_channel["last_struct_hit"] = covered
        else:
            struct_cov = 0.0
            self.undecidable_channel["last_struct_hit"] = 0
        self.undecidable_channel["struct_coverage_history"].append(struct_cov)
        self.undecidable_channel["last_struct_coverage"] = struct_cov''',
))


# ---------- fix-11：run_layer 覆盖率打印 ----------
PATCHES.append((
    "fix-11 run_layer 覆盖率打印列出两类构成",
    r'''                        # v1.21.19 [P1-2] 打印结构覆盖率
                        if struct_cov is not None:
                            self.vp(f"   📘 不可判定结构覆盖率 "
                                    f"{struct_cov:.0%}"
                                    f"（新结构 {len(und_amps)} 条）")''',
    r'''                        # v1.21.22 [fix-11] 打印结构覆盖率 + 两类构成
                        #   只算 independent structural_amps 对 und_aspects 的命中，
                        #   aligned_amps 另计。诚实标注来源。
                        if struct_cov is not None:
                            ch = self.pools["1"].undecidable_channel
                            n_hit = ch.get("last_struct_hit", 0)
                            n_aspects = len(ch.get("und_aspects", []))
                            n_indep = len(ch.get("structural_amps", []))
                            n_aligned = len(ch.get("aligned_amps", []))
                            self.vp(f"   📘 不可判定结构覆盖率 "
                                    f"{struct_cov:.0%}"
                                    f"（{n_hit}/{n_aspects} und_aspects 命中）")
                            self.vp(f"      ↳ 独立结构 {n_indep} 条（计入覆盖率），"
                                    f"对齐结构 {n_aligned} 条（另计）")''',
))


# ---------- fix-10：run_layer 合并 undecidable_product（修正版） ----------
PATCHES.append((
    "fix-10 run_layer 合并 undecidable_product 时处理 aligned_amps",
    r'''                    if all_und_products:
                        # 合并 structural_amps
                        merged_amps: List[str] = []
                        for up in all_und_products:
                            for s in (up.get("structural_amps") or []):
                                if not any(_similar(s, x, 0.85)
                                           for x in merged_amps):
                                    merged_amps.append(s)
                        last_und = all_und_products[-1]
                        view.undecidable_product = {
                            "why_undecidable": last_und.get("why_undecidable", ""),
                            "structural_amps": merged_amps[:10],
                            "clarity": last_und.get("clarity", 0.0),
                            "distance": last_und.get("distance", 1.0),
                        }''',
    r'''                    if all_und_products:
                        # 合并 structural_amps
                        merged_amps: List[str] = []
                        for up in all_und_products:
                            for s in (up.get("structural_amps") or []):
                                if not any(_similar(s, x, 0.85)
                                           for x in merged_amps):
                                    merged_amps.append(s)
                        # v1.21.22 [fix-10] aligned_amps 单独合并
                        merged_aligned: List[str] = []
                        for up in all_und_products:
                            for s in (up.get("aligned_amps") or []):
                                if not any(_similar(s, x, 0.85)
                                           for x in merged_aligned):
                                    merged_aligned.append(s)
                        last_und = all_und_products[-1]
                        view.undecidable_product = {
                            "why_undecidable": last_und.get("why_undecidable", ""),
                            "structural_amps": merged_amps[:10],
                            "aligned_amps": merged_aligned[:10],
                            "clarity": last_und.get("clarity", 0.0),
                            "distance": last_und.get("distance", 1.0),
                        }''',
))


# ---------- fix-9：_probe_research 延迟打印措辞 ----------
PATCHES.append((
    "fix-9 _probe_research 延迟打印改措辞",
    r'''        for d in view.deferrals:
            self.vp(f"   ⏳ 延迟：子问题[{d['sub_id']}]"
                    f"（回访条件：{d['revisit_condition']}）")''',
    r'''        for d in view.deferrals:
            # v1.21.22 [fix-9] 这里只打印"延迟意图"，
            #   实际延迟状态由 update_deferrals 处理后决定：
            #   若本圈 engagements 同时提及该子问题，deferral 会被 handled。
            self.vp(f"   ⏳ 延迟意图：子问题[{d['sub_id']}]"
                    f"（回访条件：{d['revisit_condition']}）")''',
))


# ---------- fix-9：run_layer 债务打印后加实际挂账 ----------
PATCHES.append((
    "fix-9 run_layer update_deferrals 后打印实际挂账状态",
    r'''                    if any(st[k] for k in ("new", "handled", "escalated",
                                           "answered", "refined")):
                        self.vp(f"   ⏳ 债务：新增{st['new']} 确认{st['confirmed']} "
                                f"清偿{st['handled']} 升级{st['escalated']} "
                                f"回答{st['answered']} 深入{st['refined']}")''',
    r'''                    if any(st[k] for k in ("new", "handled", "escalated",
                                           "answered", "refined")):
                        self.vp(f"   ⏳ 债务：新增{st['new']} 确认{st['confirmed']} "
                                f"清偿{st['handled']} 升级{st['escalated']} "
                                f"回答{st['answered']} 深入{st['refined']}")
                    # v1.21.22 [fix-9] 打印 update_deferrals 之后的实际挂账状态。
                    #   view 里的「延迟意图」不一定是最终状态：
                    #   engagements 里同时出现该子问题时，deferral 会被 handled。
                    #   不打印这行会让 view 与 pool 状态看起来矛盾。
                    _actual_deferred = [
                        d for d in self.pools["1"].deferrals
                        if d.get("status") == "deferred"]
                    if _actual_deferred:
                        for _d in _actual_deferred[-3:]:
                            self.vp(f"      ⏳ 实际挂账：子问题"
                                    f"[{_d.get('sub_id')}] "
                                    f"（回访条件："
                                    f"{_d.get('revisit_condition', '')}）")''',
))


# ---------- fix-11：save_result 渲染 aligned_amps ----------
PATCHES.append((
    "fix-11 save_result 渲染 aligned_amps",
    r'''            if v.get("undecidable_product") and v["undecidable_product"].get("structural_amps"):
                up = v["undecidable_product"]
                f.write("\n**📘 不可判定通道**：\n")
                f.write(f"- why_undecidable：{up.get('why_undecidable','')}\n")
                f.write(f"- clarity：{up.get('clarity')}\n")
                for sa in (up.get("structural_amps") or []):
                    f.write(f"- structural_amp：{sa}\n")''',
    r'''            if v.get("undecidable_product") and v["undecidable_product"].get("structural_amps"):
                up = v["undecidable_product"]
                f.write("\n**📘 不可判定通道**：\n")
                f.write(f"- why_undecidable：{up.get('why_undecidable','')}\n")
                f.write(f"- clarity：{up.get('clarity')}\n")
                f.write("- 独立结构（计入覆盖率）：\n")
                for sa in (up.get("structural_amps") or []):
                    f.write(f"  - structural_amp：{sa}\n")
                # v1.21.22 [fix-11] aligned_amps 单独列出，标注不参与覆盖率
                if up.get("aligned_amps"):
                    f.write("- 对齐 und_aspects（另计，不参与覆盖率）：\n")
                    for aa in up["aligned_amps"]:
                        f.write(f"  - aligned_amp：{aa}\n")''',
))


# ---------- fix-11：DGTF._render 渲染 aligned_amps ----------
PATCHES.append((
    "fix-11 DGTF._render 渲染 aligned_amps",
    r'''        if view.undecidable_product and view.undecidable_product.get("structural_amps"):
            up = view.undecidable_product
            lines += ["", "【📘 不可判定通道】",
                      f"  why_undecidable：{up.get('why_undecidable','')}",
                      f"  clarity：{up.get('clarity')}"]
            for sa in up.get("structural_amps", []):
                lines.append(f"  structural_amp：{sa}")''',
    r'''        if view.undecidable_product and view.undecidable_product.get("structural_amps"):
            up = view.undecidable_product
            lines += ["", "【📘 不可判定通道】",
                      f"  why_undecidable：{up.get('why_undecidable','')}",
                      f"  clarity：{up.get('clarity')}",
                      "  独立结构（计入覆盖率）："]
            for sa in up.get("structural_amps", []):
                lines.append(f"    structural_amp：{sa}")
            # v1.21.22 [fix-11] aligned_amps 单独渲染
            if up.get("aligned_amps"):
                lines.append("  对齐 und_aspects（另计，不参与覆盖率）：")
                for aa in up["aligned_amps"]:
                    lines.append(f"    aligned_amp：{aa}")''',
))


# ============================================================
# 版本号 + docstring 更新
# ============================================================
def make_version_patches(old_ver: str, new_ver: str):
    patches = []

    old_header = (
        f'元 DGTF · v{old_ver}\n\n'
        f'v{old_ver} 相对 v1.21.20 的改动（研究层 4 条 fix）：'
    )
    new_header = (
        f'元 DGTF · v{new_ver}\n\n'
        f'v{new_ver} 相对 v{old_ver} 的改动'
        f'（研究层 5 条 fix，从诚实原则出发）：\n'
        '\n'
        '  [fix-8]  _he 的 prompt 弱化 und_aspects 约束，明确禁止复述\n'
        '  [fix-9]  延迟打印区分"意图"与"实际状态"\n'
        '  [fix-10] schema 分 structural_amps / aligned_amps，\n'
        '           结构覆盖率只算前者\n'
        '  [fix-11] 日志和渲染里同时列出独立结构、对齐结构\n'
        '  [fix-12] _he 的 prompt 要求"有 & 就至少 1 条，\n'
        '           没有就明确说未生"；允许空数组，禁止硬凑\n'
        '\n'
        f'v{old_ver} 相对 v1.21.20 的改动（研究层 4 条 fix）：'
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
        print("用法: python bump_and_patch_122.py <源文件>")
        print("例如: python bump_and_patch_122.py 元DGTF-V1.21.21.py")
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
        print("\n请确认源文件是 元DGTF-V1.21.21 的原始未改动版本。")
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
    print("  · 结构覆盖率不再因复述 und_aspects 而恒 100%")
    print("  · 日志里同时出现 '独立结构 N 条（计入覆盖率）'")
    print("    和 '对齐结构 M 条（另计）'")
    print("  · 若 LLM 确实没有新 &，_he 会明确返回空数组")
    print("  · '⏳ 延迟意图' 与 '⏳ 实际挂账' 分别打印")


if __name__ == "__main__":
    main()