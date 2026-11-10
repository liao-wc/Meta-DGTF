#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes10.py · v1.21.8

行为变化（本脚本开始采用）：
    读源文件 → 应用补丁 → 写到「新版本号对应的文件」。
    源文件保持原样，不备份、不覆盖。

    python apply_v121_fixes10.py 元DGTF-V1.21.7.py
    → 生成 元DGTF-V1.21.8.py

改动内容：

  [A] 每层每圈结束打印该圈 view，并附一段大白话
      - 新增 _plain_speak() / _summarize_views()
      - run_layer 里收集 views_per_round
      - 每圈结束就地打印 view.manifest + 【大白话】
      - --quiet 时跳过（不额外调 LLM）

  [B] 螺旋停止时打印全层总结（锚定原始问题）+ 大白话
      - 位于 run_layer 末尾、return view 之前
      - 先打停止原因、再打总结、最后打总结的大白话

  [D] __version__ 升到 "1.21.8"

用法:
    python apply_v121_fixes10.py 元DGTF-V1.21.7.py --dry-run
    python apply_v121_fixes10.py 元DGTF-V1.21.7.py
    python apply_v121_fixes10.py 元DGTF-V1.21.7.py -o 自定义名.py
"""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple

PATCHES: List[Tuple[str, str, str, Optional[str]]] = []

# ── A-1 · 加两个辅助方法（放 _rounds_plan 之前）
PATCHES.append((
    "A-1 · 加 _plain_speak / _summarize_views",
    '''    def _rounds_plan(self, rounds):''',
    '''    # ---------- v1.21.8 [fixes10] 大白话 & 全层总结 ----------
    def _plain_speak(self, text: str, original_question: str) -> str:
        """把一段偏学理的文本用大白话复述。失败时返回原文，不打断主流程。"""
        if not text or not text.strip():
            return ""
        system = (
            "你是一个把学术话翻译成大白话的人。\\n"
            "给你一段关于某个问题的分析文本，用日常口语重讲一遍，"
            "让没读过原文的人也能听懂。\\n"
            "要求：\\n"
            "1. 保持原意，不要加新结论，不要省略关键转折。\\n"
            "2. 不用比喻堆叠，不用排比，不用'综上所述'这类套话。\\n"
            "3. 允许说'这里没想清楚'或'这段没结论'——如果原文是那样。\\n"
            "4. 长度大约是原文的 1/3 到 1/2。\\n"
            "直接输出大白话，不要加'大白话：'这样的前缀。"
        )
        user = (
            f"【原始问题】\\n{original_question}\\n\\n"
            f"【要翻译的文本】\\n{text[:2500]}"
        )
        try:
            out = self.llm.call(system, user, 0.6, 1200)
            return (out or "").strip() or text
        except Exception as e:
            logger.warning("大白话复述失败（%s），返回原文", e)
            return text

    def _summarize_views(self, views: List[dict],
                         original_question: str) -> str:
        """把多圈的 view 汇总成一份锚定原始问题的总结。"""
        if not views:
            return ""
        parts = []
        for i, v in enumerate(views, 1):
            role = v.get("role", "?")
            manifest = v.get("manifest", "")
            if not manifest:
                continue
            parts.append(f"【第 {i} 圈 · {role}】\\n{manifest[:1500]}")
        if not parts:
            return ""
        system = (
            "你是【全层总结者】。给你某一层（修行/研究/对撞/元）多圈依次"
            "显形的 view 片段，请把它们汇总成一份总结：\\n"
            "1. 这份总结必须锚定原始问题——说清楚这一层相对原始问题走到了哪。\\n"
            "2. 不要复述每一圈的话；只讲：起点在哪、中间分了几步、"
            "最后停在哪里、哪些是未生/悬置。\\n"
            "3. 若各圈之间有明显推进或反转，明确说出来。\\n"
            "4. 允许诚实说'这一层最后也没有给出答案'。\\n"
            "5. 不总结套话，不用'综上所述'这类词。\\n"
            "6. 长度 300-600 字。\\n"
            "直接输出总结正文。"
        )
        user = (
            f"【原始问题】\\n{original_question}\\n\\n"
            + "\\n\\n".join(parts)
        )
        try:
            out = self.llm.call(system, user, 0.5, 2000)
            return (out or "").strip()
        except Exception as e:
            logger.warning("全层总结失败（%s）", e)
            return ""

    def _rounds_plan(self, rounds):''',
    "v1.21.8 [fixes10] 大白话 & 全层总结",
))

# ── A-2 · run_layer 声明 views_per_round
PATCHES.append((
    "A-2 · run_layer 声明 views_per_round",
    '''            # v1.21 研究层双通道：跨圈累积
            all_dec_products: List[dict] = []
            all_und_products: List[dict] = []''',
    '''            # v1.21 研究层双通道：跨圈累积
            all_dec_products: List[dict] = []
            all_und_products: List[dict] = []
            # v1.21.8 [fixes10] 各圈 view 历史，用于全层总结
            views_per_round: List[dict] = []''',
    "v1.21.8 [fixes10] 各圈 view 历史",
))

# ── A-3 · 每圈结束打印 view + 大白话
PATCHES.append((
    "A-3 · 每圈结束打印 view + 大白话",
    '''                round_log.append({
                    "round": layer_no, "role": role,
                    "new_amps": len(new_amps), "new_threads": len(new_threads),
                    "idle_amp": idle_new_amp, "idle_thread": idle_new_thread,
                    "idle_stall": idle_stall, "why": stall_why,
                })

                seeds = select_probe_focus(''',
    '''                round_log.append({
                    "round": layer_no, "role": role,
                    "new_amps": len(new_amps), "new_threads": len(new_threads),
                    "idle_amp": idle_new_amp, "idle_thread": idle_new_thread,
                    "idle_stall": idle_stall, "why": stall_why,
                })

                # v1.21.8 [fixes10] 本圈 view 收集 + 打印 + 大白话
                views_per_round.append({
                    "round": layer_no,
                    "role": role,
                    "manifest": view.manifest or "",
                })
                if self.verbose:
                    entry_label = _LAYER_LABEL.get(entry, entry)
                    bar = "━" * 60
                    print(f"\\n{bar}")
                    print(f"━━━ {entry_label} · 第 {layer_no}/{rounds_n} 圈 · "
                          f"{role} · view ━━━")
                    print(bar)
                    print(view.manifest or "（此处未生）")
                    if view.manifest and view.manifest != "（此处未生）":
                        plain = self._plain_speak(view.manifest, question)
                        if plain:
                            print(f"\\n【大白话】\\n{plain}")
                    print(bar)

                seeds = select_probe_focus(''',
    "v1.21.8 [fixes10] 本圈 view 收集 + 打印 + 大白话",
))

# ── B · run_layer 末尾全层总结
PATCHES.append((
    "B · 螺旋停止后打印全层总结 + 大白话",
    '''            if "self" in self.channels and view is not None:
                self.self_text = MemoryChannel.accumulate_self(
                    self.self_text, entry, view, self._mcfg)
            return view''',
    '''            if "self" in self.channels and view is not None:
                self.self_text = MemoryChannel.accumulate_self(
                    self.self_text, entry, view, self._mcfg)

            # v1.21.8 [fixes10] 全层总结（锚定原始问题）+ 大白话
            if view is not None and views_per_round and self.verbose:
                entry_label = _LAYER_LABEL.get(entry, entry)
                stop_reason = view.stop_reason or "（未标停止原因）"
                bar = "━" * 60
                print(f"\\n{bar}")
                print(f"━━━ {entry_label} · 全层总结 "
                      f"（共 {len(views_per_round)} 圈）━━━")
                print(bar)
                print(f"停止原因：{stop_reason}")
                summary = self._summarize_views(views_per_round, question)
                if summary:
                    print(f"\\n【锚定原始问题的总结】\\n{summary}")
                    plain_summary = self._plain_speak(summary, question)
                    if plain_summary:
                        print(f"\\n【大白话】\\n{plain_summary}")
                else:
                    print("\\n（总结未生）")
                print(bar)

            return view''',
    "v1.21.8 [fixes10] 全层总结",
))

# ── D · 版本号
PATCHES.append((
    "D · __version__ 升到 1.21.8",
    '''__version__ = "1.21.7"''',
    '''__version__ = "1.21.8"''',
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


def _extract_version(text: str) -> Optional[str]:
    m = re.search(r'__version__\s*=\s*"([0-9]+(?:\.[0-9]+)*)"', text)
    return m.group(1) if m else None


def _make_out_path(src: Path, new_version: str,
                   explicit: Optional[str]) -> Path:
    """生成输出路径：同目录，元DGTF-V<new_version>.py。
    若同名已存在或与源同名，加 -1/-2 后缀，不覆盖任何已有文件。
    若用户用 -o 指定，则用指定路径。
    """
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
        # 源文件名 == 目标文件名（罕见）：加 -1
        for i in range(1, 100):
            cand = d / f"{base}-{i}.py"
            if not cand.exists():
                return cand
    return out


def main():
    ap = argparse.ArgumentParser(
        description="fixes10：每圈 view + 大白话 + 全层总结 · "
                    "生成新版本文件（不覆盖源文件）")
    ap.add_argument("target",
                    help="源文件路径，例如 元DGTF-V1.21.7.py")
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
        print(f"\n✗ 输出文件已存在，为保护未覆盖：{out_path}")
        print("  用 -o 指定别的名字，或删掉已存在的文件。")
        sys.exit(2)

    out_path.write_text(new_text, encoding="utf-8")
    print(f"\n已生成：{out_path}")

    print("\n验证：")
    print(f'  python {out_path.name} "我们所处的世界是真实的吗？" '
          '--route "0,1" --rounds "0:2,1:2"')
    print("\n期望：")
    print("  · 每圈结束打一块「━━━ 修行 · 第 N/M 圈 · 角色 · view ━━━」")
    print("    内含 view 原文 + 【大白话】")
    print("  · 每层末尾打一块「━━━ 修行 · 全层总结（共 N 圈）━━━」")
    print("    内含停止原因 + 【锚定原始问题的总结】 + 【大白话】")
    print("  · --quiet 时跳过，不额外调 LLM")


if __name__ == "__main__":
    main()