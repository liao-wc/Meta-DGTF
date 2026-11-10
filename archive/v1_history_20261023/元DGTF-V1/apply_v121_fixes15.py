#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes15.py · v1.21.13

成本优化（档 A + 档 B）：

  [A1] fixes10 展示层改 config 开关，默认关
       - DEFAULT_CONFIG["output"] 新增 plain_speak / layer_summary
       - 每圈 view 大白话 → 仅当 plain_speak=True
       - 全层总结 + 总结大白话 → 仅当 layer_summary=True

  [B1] _self_check 只在 quality_flags 非空时跑
       - 无异常时不自省；有异常时仍自省

  [B2] _re_evaluate_pool 只在本圈 &/线头 有新增时跑
       - 池静止时跳过极性重估

  预期节省：每次完整跑减少约 25 次 LLM 调用（-21%）。
  默认关掉展示层后不影响主流程判断。

生成策略：读源文件 → 写到新版本号文件，源文件不动。

用法:
    python apply_v121_fixes15.py 元DGTF-V1.21.12.py --dry-run
    python apply_v121_fixes15.py 元DGTF-V1.21.12.py
    # 生成 元DGTF-V1.21.13.py
"""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple

PATCHES: List[Tuple[str, str, str, Optional[str]]] = []

# ── P2 · 每圈 view 打印段的大白话加开关
PATCHES.append((
    "P2 · 每圈 view 大白话加开关",
    '''                if self.verbose:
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
                    print(bar)''',
    '''                if self.verbose:
                    entry_label = _LAYER_LABEL.get(entry, entry)
                    bar = "━" * 60
                    print(f"\\n{bar}")
                    print(f"━━━ {entry_label} · 第 {layer_no}/{rounds_n} 圈 · "
                          f"{role} · view ━━━")
                    print(bar)
                    print(view.manifest or "（此处未生）")
                    # v1.21.13 [fixes15-A1] 大白话改为开关控制（默认关）
                    if (view.manifest
                            and view.manifest != "（此处未生）"
                            and self.config["output"].get(
                                "plain_speak", False)):
                        plain = self._plain_speak(view.manifest, question)
                        if plain:
                            print(f"\\n【大白话】\\n{plain}")
                    print(bar)''',
    "v1.21.13 [fixes15-A1] 大白话改为开关控制",
))

# ── P3 · 全层总结段加开关
PATCHES.append((
    "P3 · 全层总结加开关",
    '''            if view is not None and views_per_round and self.verbose:
                entry_label = _LAYER_LABEL.get(entry, entry)
                stop_reason = view.stop_reason or "（未标停止原因）"''',
    '''            # v1.21.13 [fixes15-A1] 全层总结改为开关控制（默认关）
            if (view is not None
                    and views_per_round
                    and self.verbose
                    and self.config["output"].get("layer_summary", False)):
                entry_label = _LAYER_LABEL.get(entry, entry)
                stop_reason = view.stop_reason or "（未标停止原因）"''',
    "v1.21.13 [fixes15-A1] 全层总结改为开关控制",
))

# ── P4 · self-check 加 quality_flags 条件
PATCHES.append((
    "P4 · _self_check 只在 quality_flags 非空时跑",
    '''        # [动作 3] self-check
        if self.do_self_check:
            view.self_check = self._self_check(view)
            if view.self_check.get("notes"):
                self.vp(f"   🔍 self-check: {view.self_check['notes']}")''',
    '''        # [动作 3] self-check
        # v1.21.13 [fixes15-B1]：只在 quality_flags 非空时跑
        if self.do_self_check and view.quality_flags:
            view.self_check = self._self_check(view)
            if view.self_check.get("notes"):
                self.vp(f"   🔍 self-check: {view.self_check['notes']}")''',
    "v1.21.13 [fixes15-B1]",
))

# ── P5 · 极性重估加"本圈有新增"条件
PATCHES.append((
    "P5 · 极性重估只在本圈有 &/线头新增时跑",
    '''                # v1.21 [P1-1] 极性重估（每 N 圈一次）
                re_eval_n = int(sp.get("re_eval_every_n", 2))
                if re_eval_n > 0 and layer_no % re_eval_n == 0:
                    moved = self._re_evaluate_pool(entry, pool, layer_no)''',
    '''                # v1.21 [P1-1] 极性重估（每 N 圈一次）
                # v1.21.13 [fixes15-B2] 只在本圈有 &/线头新增时才跑
                cur_amps_now = [str(a.get("desc", "")) for a in pool.amps]
                cur_threads_now = [str(t.get("desc", "")) for t in pool.threads]
                added_amps_now = [d for d in cur_amps_now
                                  if not any(_similar(d, x, 0.85)
                                             for x in snap_amps)]
                added_threads_now = [d for d in cur_threads_now
                                     if not any(_similar(d, x, 0.85)
                                                for x in snap_threads)]
                re_eval_n = int(sp.get("re_eval_every_n", 2))
                if (re_eval_n > 0
                        and layer_no % re_eval_n == 0
                        and (added_amps_now or added_threads_now)):
                    moved = self._re_evaluate_pool(entry, pool, layer_no)''',
    "v1.21.13 [fixes15-B2]",
))

# ── P6 · 版本号
PATCHES.append((
    "P6 · __version__ 升到 1.21.13",
    None,
    "__version__ = \"1.21.13\"",
    None,
))

VERSION_TARGET = "1.21.13"


def apply_patches(text: str) -> Tuple[str, list, list]:
    applied, skipped, failed = [], [], []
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
        description="fixes15：成本优化（A1+B1+B2）· 生成新版本文件")
    ap.add_argument("target", help="源文件路径，例如 元DGTF-V1.21.12.py")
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

    print("\n验证：")
    print(f'  python {out_path.name}')
    print("    正常跑一遍，期望：")
    print("      · 不打印每圈 view 后的【大白话】")
    print("      · 不打印全层【锚定原始问题的总结】")
    print("      · 无 quality_flags 时无 self-check")
    print("      · 极性重估只在有新增时出现")
    print("    LLM 调用数对比上一版应减少 20%~25%")


if __name__ == "__main__":
    main()