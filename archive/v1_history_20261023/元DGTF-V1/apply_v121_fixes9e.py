#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes9e.py · v1.21.7

在保留原有非交互模式的前提下，新增交互模式。

  [C-1] argparse 加 -i / --interactive
        原有参数全部保留：--route / --rounds / --channels /
        --keep / --config / --debug / --quiet / --no-self-check。

  [C-2] 加 _interactive_run(cfg)
        交互循环：每轮问问题 → 问配置 → 运行 → 询问继续。
        不继承上一轮设置。

  [C-3] main 里加分支
        有 -i 走交互；没有 -i 走原有流程（不变）。

  [D] __version__ 升到 "1.21.7"

不含 A（expand_imbalanced 分层）、不含 B（拼写检测）。

用法:
    python apply_v121_fixes9e.py 元DGTF-V1.21.6.py --dry-run
    python apply_v121_fixes9e.py 元DGTF-V1.21.6.py
    # 成功后：
    #   copy 元DGTF-V1.21.6.py 元DGTF-V1.21.7.py
"""
from __future__ import annotations
import argparse
import shutil
import sys
from pathlib import Path
from typing import List, Optional, Tuple

PATCHES: List[Tuple[str, str, str, Optional[str]]] = []

# ── C-1 · argparse 加 -i
PATCHES.append((
    "C-1 · argparse 加 -i / --interactive",
    '''    parser.add_argument("--rounds", default="0")
    parser.add_argument("--no-self-check", action="store_true")''',
    '''    parser.add_argument("--rounds", default="0")
    parser.add_argument("-i", "--interactive", action="store_true",
                        help="交互循环：每轮问问题+重配置，"
                             "跑完询问是否继续；原有命令行参数不生效")
    parser.add_argument("--no-self-check", action="store_true")''',
    '"--interactive"',
))

# ── C-2 · 加 _interactive_run（放 def main 之前）
PATCHES.append((
    "C-2 · 加 _interactive_run",
    '''# ============================================================
# 主入口
# ============================================================
def main():''',
    '''# ============================================================
# v1.21.7 [fixes9e] 交互循环
# ============================================================
def _ask_question():
    """询问问题。返回 str；空/EOF/Ctrl+C 返回 None。"""
    try:
        q = input("\\n你问> ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return None
    return q or None


def _ask_config():
    """询问路由/圈数/通道。直接回车用默认值；Ctrl+C 返回 None。"""
    print("\\n" + "─" * 60)
    print("配置（直接回车用默认值；Ctrl+C 退出）")
    print("─" * 60)
    try:
        r = input("\\n路由 [0,1,both,all]> ").strip()
        route_str = r or "0,1,both,all"
        r = input("圈数 [0=用 hard_max]> ").strip()
        rounds_str = r or "0"
        r = input("通道 [回车=全开 / none=全关]> ").strip()
        channels_str = r
    except (EOFError, KeyboardInterrupt):
        print()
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
    try:
        c = input("\\n继续下一个问题？[y/n，默认 n]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return False
    return c in ("y", "yes")


def _interactive_run(cfg):
    """交互循环：每轮问问题 → 问配置 → 运行 → 询问继续。
    每一轮都重新问问题+重新配置，不继承上一轮。
    """
    print(f"\\n{'═'*60}")
    print(f"元 DGTF v{__version__} · 交互模式")
    print(f"{'═'*60}")
    print("每轮：问问题 → 问配置 → 运行 → 询问是否继续")
    print("任意 input 处 Ctrl+C 退出")
    print(f"{'═'*60}")

    while True:
        # ── 1. 问问题 ──
        question = _ask_question()
        if question is None:
            print("已退出。")
            return

        # ── 2. 问配置 ──
        cfg_result = _ask_config()
        if cfg_result is None:
            print("已取消。")
            return
        route_str, rounds_str, channels_str = cfg_result

        route = [x.strip() for x in route_str.split(",") if x.strip()]
        channels = _parse_channels(channels_str)

        if channels == []:
            ch_disp = "全关（历史不参与本次）"
        elif channels is None:
            ch_disp = "全开（content、context、self）"
        else:
            ch_disp = "、".join(channels)

        # ── 3. 开始信息 ──
        print(f"\\n{'═'*60}")
        print(f"元 DGTF v{__version__} · {question}")
        print(f"{'═'*60}")
        print(f"调度：{' → '.join(route)}")
        print(f"螺旋上限（每层圈数）：{rounds_str}")
        print(f"回来通道：{ch_disp}")
        print(f"{'═'*60}")

        # ── 4. 跑 ──
        meta = MetaDGTF(cfg)
        try:
            result = meta.run(question, route=route, keep={},
                              rounds=rounds_str, channels=channels)
        except Exception as e:
            print(f"\\n⚠️ 运行失败：{type(e).__name__}: {e}")
            if not _ask_continue():
                print("已退出。")
                return
            continue

        # ── 5. 摘要 ──
        print(f"\\n{'═'*60}")
        print(f"完成 | {result['llm_calls']} 次 LLM | "
              f"{result['llm_tokens']} tokens")
        n_err = sum(len(v.get("errors", []))
                    for v in result["views"].values())
        if n_err:
            print(f"⚠️  {n_err} 条失败记录（已写入输出）")
        print(f"{'═'*60}")
        try:
            save_result(result, cfg["output"]["save_dir"])
        except Exception as e:
            print(f"⚠️ 保存失败：{e}")

        # ── 6. 询问继续 ──
        if not _ask_continue():
            print("已退出。")
            return


# ============================================================
# 主入口
# ============================================================
def main():''',
    "v1.21.7 [fixes9e] 交互循环",
))

# ── C-3 · main 里加分支
PATCHES.append((
    "C-3 · main 里加交互分支",
    '''    meta = MetaDGTF(cfg)

    if args.question:''',
    '''    # v1.21.7 [fixes9e] 交互模式分支
    if args.interactive:
        _interactive_run(cfg)
        return

    meta = MetaDGTF(cfg)

    if args.question:''',
    "v1.21.7 [fixes9e] 交互模式分支",
))

# ── D · 版本号
PATCHES.append((
    "D · __version__ 升到 1.21.7",
    '''__version__ = "1.21.6"''',
    '''__version__ = "1.21.7"''',
    None,
))


def apply_patches(text: str) -> Tuple[str, list, list]:
    applied, skipped, failed = [], [], []
    for entry in PATCHES:
        if len(entry) == 3:
            name, old, new = entry
            marker = None
        else:
            name, old, new, marker = entry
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


def main():
    ap = argparse.ArgumentParser(description="fixes9e：加交互模式+升版")
    ap.add_argument("target", nargs="?", default="元DGTF-V1.21.6.py")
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

    bak = path.with_suffix(path.suffix + ".bak9e")
    shutil.copy2(path, bak)
    path.write_text(new_text, encoding="utf-8")

    print(f"\n已写回：{path}")
    print(f"已备份：{bak}")
    print("\n建议重命名，让文件名与版本号一致：")
    print(f"  copy {path.name} 元DGTF-V1.21.7.py")
    print("\n两种模式：")
    print('  非交互（旧）：python 元DGTF-V1.21.7.py "问题" '
          '--route "0,1,both,all" --rounds "0:2,1:3"')
    print('  交互（新）  ：python 元DGTF-V1.21.7.py -i')


if __name__ == "__main__":
    main()