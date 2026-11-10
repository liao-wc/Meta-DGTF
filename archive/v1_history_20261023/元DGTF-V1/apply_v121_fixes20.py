#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes20.py · v1.21.18

[显式化] 把"至少 2 圈"从 fixes19-A 的副作用提升为配置项

  背景：fixes19-A 本意是让"升级"不触发同圈收敛，但实际副作用
        扩展为所有 cov 跳变都延迟一圈。经实测，这个副作用与
        研究层相位定义（钉出支点 / 结构对撞 / 收已成形 / 四周显形）
        方向一致——第 1 圈只能看到正脸，第 2 圈才看到四周。
        但不能把"研究层设计意图"说成"副作用的产物"。因此显式化。

  改动：
    1. DEFAULT_CONFIG.spiral 加 min_rounds：
         {"0": 0, "1": 2, "both": 0, "all": 0}
       研究层默认至少 2 圈，其他层默认无门槛（0 = 不强制）。
    2. run_layer 在 if stop 之前加 gate：
         if stop and layer_no < min_r:
             stop = ""（日志标注被拦截）
    3. 版本号 1.21.17 → 1.21.18

  与 fixes19-A 的关系：
    - fixes19-A：cov_before 判收敛（具体：升级/回答不触发同圈收敛）
    - fixes20：最少圈数门槛（抽象：任何停止理由在 N 圈前都拦截）
    两者并存，各有作用。用户可通过 min_rounds 单独控制"最少几圈"。

生成策略：读源文件 → 写到新版本号文件，源文件不动。
"""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple

PATCHES: List[Tuple[str, str, str, Optional[str]]] = []

# ── C1 · DEFAULT_CONFIG 加 min_rounds ──
PATCHES.append((
    "C1 · DEFAULT_CONFIG 加 min_rounds",
    '        "re_eval_recent_k": 10,',
    '''        "re_eval_recent_k": 10,
        # v1.21.18 [fixes20] 每层最少跑 N 圈（拦截早停）
        #   0 = 不强制；研究层默认 2 圈
        "min_rounds": {
            "0": 0,
            "1": 2,
            "both": 0,
            "all": 0,
        },''',
    "v1.21.18 [fixes20] 每层最少跑 N 圈",
))

# ── C2 · run_layer 加最少圈数 gate ──
PATCHES.append((
    "C2 · run_layer 加 min_rounds 拦截",
    '''                if entry == "both" and r == 0:
                    self.pools["both"].duel_alignment["consumed"] = True
                prev_product = view.manifest or ""
                if stop:
                    view.stop_reason = stop
                    self.vp(f"   ⏹ 螺旋停止（第 {layer_no} 圈）：{stop}")
                    break''',
    '''                if entry == "both" and r == 0:
                    self.pools["both"].duel_alignment["consumed"] = True
                prev_product = view.manifest or ""
                # v1.21.18 [fixes20] 最少圈数门槛：拦截早停
                min_r = int((sp.get("min_rounds") or {}).get(entry, 0))
                if stop and layer_no < min_r:
                    self.vp(f"   ⏸ 停止理由「{stop}」被 min_rounds={min_r} "
                            f"拦截，继续第 {layer_no + 1} 圈")
                    stop = ""
                if stop:
                    view.stop_reason = stop
                    self.vp(f"   ⏹ 螺旋停止（第 {layer_no} 圈）：{stop}")
                    break''',
    "v1.21.18 [fixes20] 最少圈数门槛",
))

# ── V · 版本号 ──
PATCHES.append((
    "V · __version__ 升到 1.21.18",
    None,
    "__version__ = \"1.21.18\"",
    None,
))

VERSION_TARGET = "1.21.18"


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
        description="fixes20：min_rounds 显式化 · 生成新版本")
    ap.add_argument("target", help="源文件路径，例如 元DGTF-V1.21.17.py")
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