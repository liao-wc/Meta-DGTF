#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes14.py · v1.21.12

交互输入校验：所有 input 点加格式验证与重输提示。

  _ask_question  —— 空 = 退出；非空返回
  _ask_config    —— 拆成 _ask_route / _ask_rounds / _ask_channels
                    每项独立循环验证，非法则打印示例 + 重输该项
  _ask_continue  —— 非法输入提示重输；空/回车 = 退出

  v1.21.11 的 _rounds_plan 容忍缺冒号一并带上。

用法:
    python apply_v121_fixes14.py 元DGTF-V1.21.10.py --dry-run
    python apply_v121_fixes14.py 元DGTF-V1.21.10.py
"""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path
from typing import Optional, Tuple

NEW_BLOCK = '''def _ask_question():
    """询问问题。返回 str；空/EOF/Ctrl+C 返回 None。"""
    try:
        q = input("\\n你问> ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return None
    return q or None


def _validate_route(s):
    """返回归一化后的 route_str，或 None 表示无效。空=用默认。"""
    if not s:
        return "0,1,both,all"
    s = _normalize_punct(s)
    parts = [p.strip() for p in s.split(",") if p.strip()]
    if not parts:
        return None
    valid = {"0", "1", "both", "all"}
    if any(p not in valid for p in parts):
        return None
    return ",".join(parts)


def _validate_rounds(s):
    """返回归一化后的 rounds_str，或 None 表示无效。空=用默认。"""
    if not s:
        return "0"
    s = _normalize_punct(s)
    if s.isdigit():
        n = int(s)
        if n <= 0:
            return None
        return s
    valid = {"0", "1", "both", "all"}
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        k, _, v = part.partition(":")
        k = k.strip()
        v = v.strip()
        if not v:
            m = re.match(r"^([a-zA-Z]+)(\\d+)$", k)
            if m:
                k, v = m.group(1), m.group(2)
        if k not in valid:
            return None
        if not v.isdigit() or int(v) <= 0:
            return None
    return s


def _validate_channels(s):
    """返回归一化后的 channels_str，或 None 表示无效。空=用默认。"""
    if not s:
        return ""
    s = _normalize_punct(s)
    if s.strip().lower() == "none":
        return "none"
    valid = {"content", "context", "self"}
    parts = [p.strip().lower() for p in s.split(",") if p.strip()]
    if not parts:
        return ""
    if any(p not in valid for p in parts):
        return None
    return ",".join(parts)


def _ask_route():
    while True:
        try:
            r = input("\\n路由 [0,1,both,all]> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        v = _validate_route(r)
        if v is not None:
            return v
        print("   ✗ 路由格式不对。可用：0 / 1 / both / all，用逗号分隔")
        print("     例：0,1,both,all  或  0,1,all  或  1")
        print("     （直接回车用默认 0,1,both,all）")


def _ask_rounds():
    while True:
        try:
            r = input("圈数 [0=用 hard_max]> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        v = _validate_rounds(r)
        if v is not None:
            return v
        print("   ✗ 圈数格式不对。可用：")
        print("     数字（所有层同圈数）：3")
        print("     层:圈数 列表：0:2,1:2,both:3,all:3")
        print("     缺冒号也可：0:2,1:2,both3,all3")
        print("     直接回车 = 用 hard_max")


def _ask_channels():
    while True:
        try:
            r = input("通道 [回车=全开 / none=全关]> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        v = _validate_channels(r)
        if v is not None:
            return v
        print("   ✗ 通道名不对。可用：content / context / self")
        print("     用逗号分隔，如 content,self")
        print("     直接回车=全开；none=全关")


def _ask_config():
    """询问路由/圈数/通道。每项带格式校验，非法则提示重输。
    直接回车用默认值；Ctrl+C 返回 None。
    """
    print("\\n" + "─" * 60)
    print("配置（直接回车用默认值；Ctrl+C 退出）")
    print("─" * 60)
    route_str = _ask_route()
    if route_str is None:
        return None
    rounds_str = _ask_rounds()
    if rounds_str is None:
        return None
    channels_str = _ask_channels()
    if channels_str is None:
        return None
    return route_str, rounds_str, channels_str


def _parse_channels(channels_str):
    """解析通道字符串。None=用配置默认；[]=全关。"""
    if not channels_str:
        return None
    raw = [x.strip() for x in channels_str.split(",") if x.strip()]
    if raw == ["none"]:
        return []
    return [MemoryChannel.check(x) for x in raw]


def _ask_continue():
    while True:
        try:
            c = input("\\n继续下一个问题？[y/n，默认 n]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return False
        if c in ("", "n", "no", "q", "quit", "exit"):
            return False
        if c in ("y", "yes"):
            return True
        print("   ✗ 请输入 y 或 n（回车=退出）")


'''

VERSION_TARGET = "1.21.12"


def apply_patches(text: str) -> Tuple[str, list, list]:
    applied, failed = [], []

    # 1. regex 一次性替换 _ask_question ... _ask_continue 整段
    pattern = re.compile(
        r'def _ask_question\(\):.*?(?=\ndef _interactive_run\()',
        re.DOTALL,
    )
    if not pattern.search(text):
        failed.append("regex _ask_question.._ask_continue 未命中")
    else:
        # 用 lambda 避免 re 把 NEW_BLOCK 里的 \d 当模板转义
        text, n = pattern.subn(lambda m: NEW_BLOCK, text)
        applied.append(f"交互函数整段替换（{n} 处）")

    # 2. _rounds_plan 容忍缺冒号
    old_rp = '''        elif isinstance(rounds, str) and ":" in rounds:
            for part in rounds.split(","):
                if ":" not in part:
                    continue
                k, _, v = part.partition(":")
                k, v = k.strip(), v.strip()
                if k in _ENTRIES:
                    per[k] = max(1, int(v or 0) or hard)'''
    new_rp = '''        elif isinstance(rounds, str) and (":" in rounds or "," in rounds):
            for part in rounds.split(","):
                part = part.strip()
                if not part:
                    continue
                k, _, v = part.partition(":")
                k = k.strip()
                v = v.strip()
                # v1.21.12 [fixes14] 容忍缺冒号：both3 → key=both, val=3
                if not v:
                    m = re.match(r"^([a-zA-Z]+)(\\d+)$", k)
                    if m:
                        k, v = m.group(1), m.group(2)
                if k in _ENTRIES:
                    try:
                        per[k] = max(1, int(v or 0) or hard)
                    except (TypeError, ValueError):
                        self.vp(f"   ⚠️ 圈数段 {part!r} 的值不是整数，忽略")
                else:
                    self.vp(f"   ⚠️ 圈数段 {part!r} 的入口 {k!r} 未知，忽略")'''
    if new_rp in text:
        applied.append("_rounds_plan 容忍缺冒号（已是新版）")
    elif old_rp in text:
        text = text.replace(old_rp, new_rp, 1)
        applied.append("_rounds_plan 容忍缺冒号")
    else:
        failed.append("_rounds_plan 锚点不匹配（跳过，不中止）")

    # 3. 版本号
    new_text, n = re.subn(
        r'__version__\s*=\s*"[0-9.]+"',
        f'__version__ = "{VERSION_TARGET}"',
        text, count=1)
    if n:
        text = new_text
        applied.append(f"__version__ → {VERSION_TARGET}")
    else:
        failed.append("__version__ 未找到")

    return text, applied, failed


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
        description="fixes14：交互输入校验 + 重输提示 · 生成新版本文件")
    ap.add_argument("target", help="源文件路径，例如 元DGTF-V1.21.10.py")
    ap.add_argument("-o", "--output", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    path = Path(args.target)
    if not path.exists():
        print(f"✗ 找不到文件：{path}", file=sys.stderr)
        sys.exit(1)

    orig = path.read_text(encoding="utf-8")
    new_text, applied, failed = apply_patches(orig)

    print(f"源文件：{path}")
    print(f"已应用  ：{len(applied)}")
    for n in applied:
        print(f"   ✓ {n}")
    if failed:
        print(f"\n未应用  ：{len(failed)}")
        for n in failed:
            print(f"   ✗ {n}")
        core_ok = any("交互函数整段替换" in a for a in applied)
        if not core_ok:
            print("\n中止：核心替换失败，未生成任何文件。")
            sys.exit(2)
        print("\n（非核心项失败，继续生成）")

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