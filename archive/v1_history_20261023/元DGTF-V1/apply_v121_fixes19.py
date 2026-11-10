#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes19.py · v1.21.17

[修复 A] 研究层收敛判定用"升级前"的池

  问题：update_deferrals 处理 escalations 时，会把子问题的
        decidability 从 decidable 改成 undecidable。这会缩小
        coverage_of 的分母，让 cov 从 40% 之类跳到 100%，
        当圈就触发 dec_tracker.mark_converged → 研究层 1 圈收敛。

  修法：update_deferrals 之前先算 cov_before，用它判 dec_tracker；
        cov_after 仍打印给用户看，若跳变会显示"（升级前 X%）"。

  效果：升级不能触发同圈收敛，至少再跑 1 圈让升级被消化。

生成策略：读源文件 → 写到新版本号文件，源文件不动。
"""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple

PATCHES: List[Tuple[str, str, str, Optional[str]]] = []

PATCHES.append((
    "A · 收敛判定用升级前的池",
    '''                if entry == "1":
                    st = update_deferrals(
                        self.pools[entry], view, layer_no, sp)
                    if any(st[k] for k in ("new", "handled", "escalated",
                                           "answered")):
                        self.vp(f"   ⏳ 债务：新增{st['new']} 确认{st['confirmed']} "
                                f"清偿{st['handled']} 升级{st['escalated']} "
                                f"回答{st['answered']}")
                    cov = coverage_of(self.pools[entry], sp)
                    if cov is not None:
                        self.vp(f"   📊 可判定覆盖率 {cov:.0%}")
                    else:
                        self.vp("   📊 可判定覆盖率 N/A"
                                "（无 decidable 子问题，可判定通道不适用）")
                    # v1.21 [P0-3] 双通道追踪器更新
                    if self.dec_tracker is not None and self.und_tracker is not None:
                        # 可判定通道：只在 cov 有效时更新（None 表示通道不存在）
                        if cov is not None:
                            answered = sum(
                                1 for s in self.pools["1"].sub_questions
                                if s.get("decidability") == "decidable"
                                and s.get("status") == "answered")
                            self.dec_tracker.update_decidable(cov, answered)
                            if cov >= 0.7 and not self.dec_tracker.converged:
                                self.dec_tracker.mark_converged(layer_no)
                                self.vp(f"   📗 可判定通道收敛（第 {layer_no} 圈）")''',
    '''                if entry == "1":
                    # v1.21.17 [fixes19-A] 收敛判定用升级前的池：
                    #   先算 cov_before（update_deferrals 之前），
                    #   dec_tracker 用它判收敛；cov_after 仍打印给用户看。
                    cov_before = coverage_of(self.pools[entry], sp)
                    st = update_deferrals(
                        self.pools[entry], view, layer_no, sp)
                    if any(st[k] for k in ("new", "handled", "escalated",
                                           "answered")):
                        self.vp(f"   ⏳ 债务：新增{st['new']} 确认{st['confirmed']} "
                                f"清偿{st['handled']} 升级{st['escalated']} "
                                f"回答{st['answered']}")
                    cov = coverage_of(self.pools[entry], sp)
                    if cov is not None:
                        if (cov_before is not None
                                and abs(cov - cov_before) > 0.01):
                            self.vp(f"   📊 可判定覆盖率 {cov:.0%}"
                                    f"（升级前 {cov_before:.0%}）")
                        else:
                            self.vp(f"   📊 可判定覆盖率 {cov:.0%}")
                    else:
                        self.vp("   📊 可判定覆盖率 N/A"
                                "（无 decidable 子问题，可判定通道不适用）")
                    # v1.21 [P0-3] 双通道追踪器更新
                    if self.dec_tracker is not None and self.und_tracker is not None:
                        # v1.21.17 [fixes19-A] 用 cov_before 判收敛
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
    "v1.21.17 [fixes19-A]",
))

PATCHES.append((
    "V · __version__ 升到 1.21.17",
    None,
    "__version__ = \"1.21.17\"",
    None,
))

VERSION_TARGET = "1.21.17"


def apply_patches(text: str) -> Tuple[str, list, list]:
    applied, skipped, failed = [], [], []
    for entry in PATCHES:
        if len(entry) == 3:
            name, old, new = entry
            marker = None
        else:
            name, old, new, marker = entry
        if old is None and name.startswith("V ·"):
            new_text, n = re.subn(
                r'__version__\s*=\s*"[0-9.]+"',
                f'__version__ = "{VERSION_TARGET}"',
                text, count=1)
            if n:
                text = new_text
                applied.append(name)
            else:
                failed.append(name)
            continue
        if marker and marker in text:
            skipped.append(name)
            continue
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


def _extract_version(text: str) -> Optional[str]:
    m = re.search(r'__version__\s*=\s*"([0-9]+(?:\.[0-9]+)*)"', text)
    return m.group(1) if m else None


def _make_out_path(src: Path, new_version: str,
                   explicit: Optional[str]) -> Path:
    if explicit:
        return Path(explicit)
    d = src.parent
    base = f"元DGTF-V{new_version}"
    out = d / f"{base}.py"
    if out.exists() and out.resolve() != src.resolve():
        for i in range(1, 100):
            cand = d / f"{base}-{i}.py"
            if not cand.exists():
                return cand
    if out.resolve() == src.resolve():
        for i in range(1, 100):
            cand = d / f"{base}-{i}.py"
            if not cand.exists():
                return cand
    return out


def main():
    ap = argparse.ArgumentParser(
        description="fixes19：收敛判定用升级前的池 · 生成新版本")
    ap.add_argument("target", help="源文件路径，例如 元DGTF-V1.21.16.py")
    ap.add_argument("-o", "--output", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    path = Path(args.target)
    if not path.exists():
        print(f"✗ 找不到文件：{path}", file=sys.stderr)
        sys.exit(1)

    orig = path.read_text(encoding="utf-8")
    new_text, applied, problems = apply_patches(orig)

    print(f"源文件：{path}")
    print(f"补丁总数：{len(PATCHES)}")
    print(f"已应用  ：{len(applied)}")
    for n in applied:
        print(f"   ✓ {n}")
    if problems:
        print(f"\n未应用  ：{len(problems)}")
        for n in problems:
            print(f"   ✗ {n}")
        print("\n中止：锚点不匹配，未生成任何文件。")
        sys.exit(2)

    new_version = _extract_version(new_text) or "unknown"
    out_path = _make_out_path(path, new_version, args.output)

    print(f"\n新版本号：{new_version}")
    print(f"输出文件：{out_path}")
    print(f"（源文件保持不变）")

    if args.dry_run:
        print("\n[dry-run] 未写文件。")
        return

    if out_path.exists():
        print(f"\n✗ 输出文件已存在：{out_path}")
        sys.exit(2)

    out_path.write_text(new_text, encoding="utf-8")
    print(f"\n已生成：{out_path}")


if __name__ == "__main__":
    main()