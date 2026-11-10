#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes5.py

两件事：

  S1 · 死代码清理
       Candidate.is_amp_candidate / amp_kind 里的 `yin != yang` 分支：
       _dual_judge 里 anchored = True 硬编码，非 anchored 分支永不走，
       c.yin / c.yang 恒为默认 "0"。这两处分支永远是死代码。
       保留 yin/yang 字段（序列化与渲染用），只删除判断依赖。

  S2 · position_all_same 诊断
       当某圈候选 position 全同时，把这批候选的完整信息
       （idx / attribute / position / desc / why_position / source）
       写到 outputs/diagnostic_position_<entry>_<ts>.log，
       用于后续统计 why_position 里“锚点未提及/未讨论/未涉及”的比例，
       判断根因是锚点太抽象还是 prompt 的“指向”定义太弱。

       不改判断逻辑，只加观测。诊断文件默认开启，可手动删。

用法:
    python apply_v121_fixes5.py                     # 默认改 元DGTF-V1.21.3.py
    python apply_v121_fixes5.py --dry-run
    python apply_v121_fixes5.py 元DGTF-V1.21.3.py
"""
from __future__ import annotations
import argparse
import shutil
import sys
from pathlib import Path
from typing import List, Tuple

PATCHES: List[Tuple[str, str, str]] = []

# ── S1-a · is_amp_candidate 删除 yin/yang 死分支
PATCHES.append((
    "S1a · is_amp_candidate 删除 yin/yang 死分支",
    '''    @property
    def is_amp_candidate(self) -> bool:
        # position="both" 是第三态（看不出偏向 / 视条件），不是错位。
        # 排除它：否则对撞层 both 一多，&候选就爆炸（历史日志曾达 88%）。
        if self.position == "both":
            return False
        return (self.attribute != self.position
                or self.yin != self.yang)''',
    '''    @property
    def is_amp_candidate(self) -> bool:
        # position="both" 是第三态（看不出偏向 / 视条件），不是错位。
        # 排除它：否则对撞层 both 一多，&候选就爆炸（历史日志曾达 88%）。
        # 注：yin/yang 在 anchored 模式下恒为默认值，不再进入判断。
        if self.position == "both":
            return False
        return self.attribute != self.position''',
))

# ── S1-b · amp_kind 删除 yin/yang 分支
PATCHES.append((
    "S1b · amp_kind 删除 yin/yang 分支",
    '''    @property
    def amp_kind(self) -> str:
        if self.attribute != self.position and self.yin != self.yang:
            return "both"
        if self.attribute != self.position:
            return "attr_pos"
        if self.yin != self.yang:
            return "yin_yang"
        return ""''',
    '''    @property
    def amp_kind(self) -> str:
        # yin/yang 在 anchored 模式下恒为默认值，此属性实际只会返回
        # "attr_pos" 或 ""。保留属性本身以兼容外部调用。
        if self.attribute != self.position:
            return "attr_pos"
        return ""''',
))

# ── S2 · 新增诊断方法（放在 _quality_check 之前）
PATCHES.append((
    "S2a · 新增 _dump_position_diagnostic 方法",
    '''    # ---------- [动作 5] quality_flags ----------
    def _quality_check(self, view: View, pool: Pool) -> List[str]:''',
    '''    # ---------- v1.21.3 [S2] position_all_same 诊断 ----------
    def _dump_position_diagnostic(self, view: View, anchor: str,
                                  round_no: int) -> Optional[Path]:
        """当一圈候选的 position 全同时，把这批候选的完整信息写到
        outputs/diagnostic_position_<entry>_<ts>.log。

        用途：后续统计 why_position 里出现「锚点未提及/未讨论/未涉及」
        的比例，判断 position_all_same 的根因是锚点太抽象还是
        prompt 里「指向」的定义太弱。

        不改判断逻辑，只加观测。失败静默。
        """
        if not view.candidates:
            return None
        try:
            d = Path(self.config["output"].get("save_dir", "outputs"))
            d.mkdir(parents=True, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            f = d / f"diagnostic_position_{self.entry}_{ts}.log"
            positions = [c.get("position", "?") for c in view.candidates]
            same_pos = positions[0] if positions else "?"
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(f"# position_all_same 诊断\\n")
                fh.write(f"entry={self.entry}\\n")
                fh.write(f"round={round_no}\\n")
                fh.write(f"anchor={anchor}\\n")
                fh.write(f"same_position={same_pos}\\n")
                fh.write(f"candidate_count={len(view.candidates)}\\n\\n")
                for i, c in enumerate(view.candidates, 1):
                    fh.write(
                        f"[{i}] attr={c.get('attribute','?')} "
                        f"pos={c.get('position','?')} "
                        f"src={c.get('source','?')}\\n")
                    fh.write(f"    desc: {c.get('desc','')}\\n")
                    fh.write(
                        f"    why_position: {c.get('why_position','')}\\n\\n")
            return f
        except Exception as e:
            logger.warning("position 诊断 dump 失败: %s", e)
            return None

    # ---------- [动作 5] quality_flags ----------
    def _quality_check(self, view: View, pool: Pool) -> List[str]:''',
))

# ── S2 · 在 _quality_check 里当 position_all_same 触发时调用 dump
PATCHES.append((
    "S2b · _quality_check 触发 position_all_same 时 dump",
    '''        flags = []
        dims = ("position",)
        for dim in dims:
            vals = [c.get(dim, "0") for c in view.candidates]
            if vals and len(set(vals)) == 1:
                flags.append(f"{dim}_all_same")''',
    '''        flags = []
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
    ap = argparse.ArgumentParser(description="死代码清理 + position 诊断")
    ap.add_argument("target", nargs="?", default="元DGTF-V1.21.3.py")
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

    bak = path.with_suffix(path.suffix + ".bak5")
    shutil.copy2(path, bak)
    path.write_text(new_text, encoding="utf-8")

    print(f"\n已写回：{path}")
    print(f"已备份：{bak}")

    print("\n建议验证：")
    print('  python 元DGTF-V1.21.3.py "我们所处的世界是真的是吗？" '
          '--rounds "0:2,1:3,both:2,all:2" '
          '2>&1 | Tee-Object -FilePath run_fix5.log')
    print("\n期望：")
    print("  · 若某层出现 position_all_same，日志里会多一行")
    print("    'position 诊断已写：outputs\\diagnostic_position_*.log'")
    print("  · outputs/ 下新增诊断文件")
    print("  · &候选计数不受影响（yin/yang 死分支删除，行为等价）")


if __name__ == "__main__":
    main()