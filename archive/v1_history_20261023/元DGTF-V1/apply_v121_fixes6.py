#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes6.py

两件事：

  T1 · round 字段修复
       _dump_position_diagnostic 收到 round=0 是因为 _quality_check
       在 DGTF.run 里被调用时，view.rounds_run 还没被 MetaDGTF 设置。
       改为 _quality_check 接收 round_no 参数，从 inp.round_no 传入。

  T2 · position_all_same 加 why_position 多样性判据
       现状：position 维度全同时一律报 position_all_same + 「对偶判断
             塌缩（机械全同）」。但诊断数据显示，元层的 position 全 0
             是任务定义决定的（列出的候选天然就是「未被吸收的局部」），
             why_position 各不相同。这是结构性一致，不是塌缩。

       新增 _why_position_diversity()：
         - why_position 的词汇多样性 < 0.4 → 仍报 position_all_same
         - ≥ 0.4 → 报 position_all_same_structural（描述性线索）

       _quality_verdict 相应分层：structural 不喊「塌缩」。

用法:
    python apply_v121_fixes6.py                     # 默认改 元DGTF-V1.21.4.py
    python apply_v121_fixes6.py --dry-run
    python apply_v121_fixes6.py 元DGTF-V1.21.4.py
"""
from __future__ import annotations
import argparse
import shutil
import sys
from pathlib import Path
from typing import List, Tuple

PATCHES: List[Tuple[str, str, str]] = []

# ── T1a · _quality_check 签名加 round_no，并加入 structural 判定
PATCHES.append((
    "T1a + T2a · _quality_check 签名与 position 分支",
    '''    def _quality_check(self, view: View, pool: Pool) -> List[str]:
        flags = []
        dims = ("position",)
        for dim in dims:
            vals = [c.get(dim, "0") for c in view.candidates]
            if vals and len(set(vals)) == 1:
                flags.append(f"{dim}_all_same")
                # v1.21.3 [S2] 触发 position_all_same 时 dump 诊断
                if dim == "position":
                    dumped = self._dump_position_diagnostic(
                        view, view.anchor, view.rounds_run or 0)
                    if dumped:
                        logger.info("position 诊断已写：%s", dumped)''',
    '''    def _quality_check(self, view: View, pool: Pool,
                       round_no: int = 0) -> List[str]:
        flags = []
        dims = ("position",)
        for dim in dims:
            vals = [c.get(dim, "0") for c in view.candidates]
            if vals and len(set(vals)) == 1:
                if dim == "position":
                    # v1.21.4 [T2] why_position 多样性判据：
                    #   词汇分散 → 结构性一致（position_all_same_structural）
                    #   词汇重复 → 真塌缩（position_all_same）
                    div = self._why_position_diversity(view.candidates)
                    if div >= 0.4:
                        flags.append(f"{dim}_all_same_structural")
                    else:
                        flags.append(f"{dim}_all_same")
                    # v1.21.3 [S2] 触发时 dump 诊断
                    dumped = self._dump_position_diagnostic(
                        view, view.anchor, round_no)
                    if dumped:
                        logger.info("position 诊断已写：%s", dumped)
                else:
                    flags.append(f"{dim}_all_same")''',
))

# ── T1b · 调用点传 round_no
PATCHES.append((
    "T1b · DGTF.run 调用 _quality_check 传 round_no",
    '''        view.quality_flags = self._quality_check(view, pool)''',
    '''        view.quality_flags = self._quality_check(
            view, pool, round_no=inp.round_no or 0)''',
))

# ── T2b · 新增 _why_position_diversity（放在 _dump_position_diagnostic 之前）
PATCHES.append((
    "T2b · 新增 _why_position_diversity 方法",
    '''    # ---------- v1.21.3 [S2] position_all_same 诊断 ----------
    def _dump_position_diagnostic(self, view: View, anchor: str,
                                  round_no: int) -> Optional[Path]:''',
    '''    # ---------- v1.21.3 [T2] why_position 多样性判据 ----------
    @staticmethod
    def _why_position_diversity(cands: List[dict]) -> float:
        """why_position 的词汇多样性（0-1）。

        用 _kw() 抽每条 why_position 的关键词，计算：
            (关键词并集的大小) / (关键词总数)
        越高说明措辞越分散，越可能是「结构性一致」而非判断塌缩。

        < 0.4 → 判为真塌缩（保留旧警告）
        ≥ 0.4 → 判为结构性一致（描述性线索）
        """
        texts = [str(c.get("why_position", "")) for c in cands
                 if c.get("why_position")]
        if len(texts) < 2:
            return 1.0
        all_kw = set()
        total = 0
        for t in texts:
            kws = _kw(t, 6)
            all_kw |= kws
            total += len(kws)
        if total == 0:
            return 1.0
        return len(all_kw) / total

    # ---------- v1.21.3 [S2] position_all_same 诊断 ----------
    def _dump_position_diagnostic(self, view: View, anchor: str,
                                  round_no: int) -> Optional[Path]:''',
))

# ── T2c · _quality_verdict 加 structural 分支
PATCHES.append((
    "T2c · _quality_verdict 区分 collapse / structural",
    '''    def _quality_verdict(self, flags: List[str]) -> str:
        if not flags:
            return "判断正常，无质量线索"
        has = lambda *ks: any(k in f for f in flags for k in ks)
        collapse = [f for f in flags if f.endswith("_all_same")]

        if has("expand_imbalanced"):
            return "阴阳展开批次不均：某一边几乎没产出候选"
        if has("too_many_amp_candidates") and collapse:
            return "对偶判断塌缩（机械全反）：& 候选比例是假象，不是真实错位"
        if has("too_many_amp_candidates"):
            return ("& 候选占比偏高（0/1 层锚点收敛时为正常现象；"
                    "both/all 层超过 0.5 需留意）")
        if collapse:
            dims = "、".join(f.split("_")[0] for f in collapse)
            return f"对偶判断塌缩（机械全同）：{dims} 维度全同，判断没起作用"''',
    '''    def _quality_verdict(self, flags: List[str]) -> str:
        if not flags:
            return "判断正常，无质量线索"
        has = lambda *ks: any(k in f for f in flags for k in ks)
        collapse = [f for f in flags if f.endswith("_all_same")]
        structural = [f for f in flags if f.endswith("_all_same_structural")]

        if has("expand_imbalanced"):
            return "阴阳展开批次不均：某一边几乎没产出候选"
        if has("too_many_amp_candidates") and collapse:
            return "对偶判断塌缩（机械全反）：& 候选比例是假象，不是真实错位"
        if has("too_many_amp_candidates"):
            return ("& 候选占比偏高（0/1 层锚点收敛时为正常现象；"
                    "both/all 层超过 0.5 需留意）")
        if collapse:
            dims = "、".join(f.split("_")[0] for f in collapse)
            return f"对偶判断塌缩（机械全同）：{dims} 维度全同，判断没起作用"
        if structural:
            dims = "、".join(f.replace("_all_same_structural", "")
                            for f in structural)
            return (f"{dims} 全同但 why_position 多样——"
                    f"结构性一致，非判断塌缩")''',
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
    ap = argparse.ArgumentParser(description="round 修复 + position 多样性判据")
    ap.add_argument("target", nargs="?", default="元DGTF-V1.21.4.py")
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

    bak = path.with_suffix(path.suffix + ".bak6")
    shutil.copy2(path, bak)
    path.write_text(new_text, encoding="utf-8")

    print(f"\n已写回：{path}")
    print(f"已备份：{bak}")

    print("\n建议验证（同题、同圈数）：")
    print('  python 元DGTF-V1.21.4.py "我们所处的世界是真的是吗？" '
          '--rounds "0:2,1:3,both:2,all:2" '
          '2>&1 | Tee-Object -FilePath run_fix6.log')
    print("\n期望：")
    print("  · position 全同的圈，若 why_position 词汇分散（多样性 ≥ 0.4），")
    print("    线索变为 position_all_same_structural，评语变为")
    print("    'position 全同但 why_position 多样——结构性一致，非判断塌缩'")
    print("  · 若 why_position 词汇重复（多样性 < 0.4），保留原警告")
    print("  · 诊断文件的 round 字段不再为 0，显示实际圈号")


if __name__ == "__main__":
    main()