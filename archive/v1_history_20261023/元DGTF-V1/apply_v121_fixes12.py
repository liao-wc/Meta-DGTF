#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes12.py · v1.21.10

  [P1] 加 _normalize_punct 工具函数
       把常见全角标点归一为半角：：，；　｜

  [P2] _rounds_plan 入口归一化 rounds 字符串
       修「0：3，1：3」全角输入落到默认 hard_max 的 bug

  [P3] main 里对 args.route / args.rounds / args.channels / args.keep
       统一归一化（覆盖非交互路径）

  [P4] _ask_config 对输入归一化 + 圈数行提示
       交互模式里输入全角也不会丢参数

  [P5] B-2 _expand_from_views 异常上屏
       上次 fixes11 未打上的补丁（best-effort，锚点不匹配则跳过）

  [P6] __version__ 升到 "1.21.10"

生成策略：读源文件 → 写到新版本号文件，源文件不动。

用法:
    python apply_v121_fixes12.py 元DGTF-V1.21.9.py --dry-run
    python apply_v121_fixes12.py 元DGTF-V1.21.9.py
    # 生成 元DGTF-V1.21.10.py
"""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple

# (name, old, new, skip_marker)
PATCHES: List[Tuple[str, str, str, Optional[str]]] = []

# ── P1 · 加 _normalize_punct（放 _spiral_for 之前）
PATCHES.append((
    "P1 · 加 _normalize_punct 工具函数",
    '''def _spiral_for(config: dict, entry: str) -> dict:''',
    '''def _normalize_punct(s) -> str:
    """v1.21.10 [fixes12] 把常见全角标点归一为半角，用于解析用户输入。

    处理：全角冒号：、逗号，、分号；、空格　、竖线｜。
    None / 空串原样返回；非字符串转 str 后处理。
    """
    if not s:
        return s
    return (str(s)
            .replace("：", ":")
            .replace("，", ",")
            .replace("；", ";")
            .replace("　", " ")
            .replace("｜", "|"))


def _spiral_for(config: dict, entry: str) -> dict:''',
    "_normalize_punct",
))

# ── P2 · _rounds_plan 归一化
PATCHES.append((
    "P2 · _rounds_plan 入口归一化",
    '''    def _rounds_plan(self, rounds):
        hard = int(self.config.get("spiral", {}).get("hard_max", 6))
        per = {}
        if isinstance(rounds, dict):''',
    '''    def _rounds_plan(self, rounds):
        hard = int(self.config.get("spiral", {}).get("hard_max", 6))
        per = {}
        # v1.21.10 [fixes12] 全角标点归一化
        if isinstance(rounds, str):
            rounds = _normalize_punct(rounds)
        if isinstance(rounds, dict):''',
    "v1.21.10 [fixes12] 全角标点归一化",
))

# ── P3 · main 里 args 归一化
PATCHES.append((
    "P3 · main 里 args 归一化",
    '''    args = parser.parse_args()

    logging.basicConfig(''',
    '''    args = parser.parse_args()

    # v1.21.10 [fixes12] 全角标点归一化（覆盖非交互路径）
    for _attr in ("route", "rounds", "channels", "keep"):
        _v = getattr(args, _attr, None)
        if isinstance(_v, str):
            setattr(args, _attr, _normalize_punct(_v))

    logging.basicConfig(''',
    "覆盖非交互路径",
))

# ── P4 · _ask_config 归一化 + 提示
PATCHES.append((
    "P4 · _ask_config 归一化 + 提示",
    '''    try:
        r = input("\\n路由 [0,1,both,all]> ").strip()
        route_str = r or "0,1,both,all"
        r = input("圈数 [0=用 hard_max]> ").strip()
        rounds_str = r or "0"
        r = input("通道 [回车=全开 / none=全关]> ").strip()
        channels_str = r''',
    '''    try:
        r = input("\\n路由 [0,1,both,all]> ").strip()
        route_str = _normalize_punct(r) or "0,1,both,all"
        print("   （提示：圈数请用半角冒号，如 0:3,1:3,both:3,all:3）")
        r = input("圈数 [0=用 hard_max]> ").strip()
        rounds_str = _normalize_punct(r) or "0"
        r = input("通道 [回车=全开 / none=全关]> ").strip()
        channels_str = _normalize_punct(r)''',
    "圈数请用半角冒号",
))

# ── P5 · B-2 best-effort
PATCHES.append((
    "P5 · B-2 _expand_from_views 异常上屏（best-effort）",
    '''            except Exception as e:
                logger.warning("展开失败(%s): %s", label, e)
                continue''',
    '''            except Exception as e:
                logger.warning("展开失败(%s): %s", label, e)
                # v1.21.10 [fixes12] 异常上屏
                self.vp(f"   ✗ {label}展开失败：{e}")
                continue''',
    "v1.21.10 [fixes12] 异常上屏",
))

# ── P6 · 版本号
PATCHES.append((
    "P6 · __version__ 升到 1.21.10",
    None,  # 特殊处理：用 regex
    "__version__ = \"1.21.10\"",
    None,
))


def apply_patches(text: str) -> Tuple[str, list, list, list]:
    applied, skipped, failed, optional_skipped = [], [], [], []
    for entry in PATCHES:
        if len(entry) == 3:
            name, old, new = entry
            marker = None
        else:
            name, old, new, marker = entry
        # 版本号特判
        if old is None and name.startswith("P6"):
            new_text, n = re.subn(
                r'__version__\s*=\s*"[0-9.]+"',
                '__version__ = "1.21.10"',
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
            # P5 是 best-effort，标为 optional_skipped
            if name.startswith("P5"):
                optional_skipped.append(name)
                continue
            failed.append(name)
            continue
        cnt = text.count(old)
        if cnt > 1:
            failed.append(f"{name}（锚点出现 {cnt} 次，不唯一）")
            continue
        text = text.replace(old, new, 1)
        applied.append(name)
    return text, applied, skipped + failed + optional_skipped, optional_skipped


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
        description="fixes12：全角标点归一化 + 交互提示 + B-2 · "
                    "生成新版本文件（不覆盖源文件）")
    ap.add_argument("target",
                    help="源文件路径，例如 元DGTF-V1.21.9.py")
    ap.add_argument("-o", "--output", default=None,
                    help="指定输出文件名；默认按新版本号生成")
    ap.add_argument("--dry-run", action="store_true",
                    help="只检查锚点，不写文件")
    args = ap.parse_args()

    path = Path(args.target)
    if not path.exists():
        print(f"✗ 找不到文件：{path}", file=sys.stderr)
        sys.exit(1)

    orig = path.read_text(encoding="utf-8")
    new_text, applied, problems, opt_skip = apply_patches(orig)

    print(f"源文件：{path}")
    print(f"补丁总数：{len(PATCHES)}")
    print(f"已应用  ：{len(applied)}")
    for n in applied:
        print(f"   ✓ {n}")
    if opt_skip:
        print(f"\nbest-effort 跳过（不影响生成）：{len(opt_skip)}")
        for n in opt_skip:
            print(f"   ⊘ {n}")
    hard_problems = [p for p in problems if p not in opt_skip]
    if hard_problems:
        print(f"\n未应用  ：{len(hard_problems)}")
        for n in hard_problems:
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
        print(f"\n✗ 输出文件已存在，为保护未覆盖：{out_path}")
        print("  用 -o 指定别的名字，或删掉已存在的文件。")
        sys.exit(2)

    out_path.write_text(new_text, encoding="utf-8")
    print(f"\n已生成：{out_path}")

    print("\n验证：")
    print(f'  python {out_path.name}')
    print("    路由回车")
    print("    圈数输入：0：3，1：3   ← 故意用全角")
    print("    通道回车")
    print("\n期望：")
    print("  · 顶部「圈数上限 修行3, 研究3, 对撞3, 元3」——全角被正确解析")
    print("  · 圈数那行前有提示「（提示：圈数请用半角冒号...）」")


if __name__ == "__main__":
    main()