#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes17.py · v1.21.15

三项：

  [A] polarity 初始值改中性占位 "?"
      _he 写入时 = "?"，由 _re_evaluate_pool 判定后填 0/1/both

  [B] 极性重估 schema 加 why，写入 polarity_why 字段
      {"revals":[{"idx":1,"polarity":"0|1|both","why":"≤20字"}]}

  [C] polarity_all_same 改：
      · 同层也触发（去掉跨层条件）
      · 加 why 多样性判据：
          why 多样（≥0.4）→ polarity_all_same_structural（结构性一致）
          why 重复（<0.4）→ polarity_all_same（真坍缩）
      · "?" 不参与

生成策略：读源文件 → 写到新版本号文件，源文件不动。
"""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple

PATCHES: List[Tuple[str, str, str, Optional[str]]] = []

# ── A1 · _he polarity 初始值改 "?" ──
PATCHES.append((
    "A1 · _he 里 polarity 初始值改 ?",
    '''        init_pol = self.entry if self.entry in ("0", "1", "both") else "both"
        amps = []
        for a in amps_in:
            if not isinstance(a, dict):
                continue
            desc = str(a.get("desc", "")).strip()[:200]
            if not desc or len(desc) < 5:
                continue
            t = str(a.get("type", "ontological")).lower()
            if t not in AMP_TYPES:
                t = "ontological"
            amps.append({"desc": desc, "type": t, "source": self.entry,
                         "polarity": init_pol})

        threads = []
        for t in threads_in:
            desc = str(t).strip()[:200]
            if not desc or len(desc) < 5:
                continue
            threads.append({"desc": desc, "kind": "thread",
                            "polarity": init_pol})''',
    '''        # v1.21.15 [fixes17-A] polarity 初始值改中性占位 "?"
        #   由 _re_evaluate_pool 判定后才填 0/1/both
        amps = []
        for a in amps_in:
            if not isinstance(a, dict):
                continue
            desc = str(a.get("desc", "")).strip()[:200]
            if not desc or len(desc) < 5:
                continue
            t = str(a.get("type", "ontological")).lower()
            if t not in AMP_TYPES:
                t = "ontological"
            amps.append({"desc": desc, "type": t, "source": self.entry,
                         "polarity": "?"})

        threads = []
        for t in threads_in:
            desc = str(t).strip()[:200]
            if not desc or len(desc) < 5:
                continue
            threads.append({"desc": desc, "kind": "thread",
                            "polarity": "?"})''',
    "v1.21.15 [fixes17-A] polarity 初始值改中性占位",
))

# ── A2 · _re_evaluate_pool prompt 适配 "?" + 加 why 字段 ──
PATCHES.append((
    "A2 · 极性重估 schema 加 why，prompt 适配 ?",
    '''        lines = "\\n".join(
            f"{n+1}. [{'&' if kind == 'amp' else '线头'}] "
            f"{it.get('desc', '')}（当前极性：{it.get('polarity', '未标')}）"
            for n, (kind, it) in enumerate(items))
        system = (
            "你是【极性重估者】。\\n"
            "对每条 & 或线头，重新判断它在这个问题里偏向哪一侧：\\n"
            "  0 = 未显 / 悬空 / 还没成形\\n"
            "  1 = 已显 / 已成立 / 已经确定\\n"
            "  both = 两端都撑得住，看不出偏向\\n"
            "严格 JSON：\\n"
            '{"revals":[{"idx":1,"polarity":"0|1|both"}]}\\n'
            + ANTI_PRETTY
        )''',
    '''        lines = "\\n".join(
            f"{n+1}. [{'&' if kind == 'amp' else '线头'}] "
            f"{it.get('desc', '')}（当前极性：{it.get('polarity') or '未标'}）"
            for n, (kind, it) in enumerate(items))
        system = (
            "你是【极性重估者】。\\n"
            "对每条 & 或线头，重新判断它在这个问题里偏向哪一侧：\\n"
            "  0 = 未显 / 悬空 / 还没成形\\n"
            "  1 = 已显 / 已成立 / 已经确定\\n"
            "  both = 两端都撑得住，看不出偏向\\n"
            "同时给 why（≤20字）：这条为什么判成这个极性。\\n"
            "严格 JSON：\\n"
            '{"revals":[{"idx":1,"polarity":"0|1|both","why":"≤20字"}]}\\n'
            + ANTI_PRETTY
        )''',
    "v1.21.15 [fixes17-A2]",
))

# ── A3 · _re_evaluate_pool 解析 why 并写入 ──
PATCHES.append((
    "A3 · 极性重估解析 why 写入",
    '''        changed = 0
        for r in (data.get("revals") or []):
            if not isinstance(r, dict):
                continue
            try:
                idx = int(r.get("idx")) - 1
            except (TypeError, ValueError):
                continue
            if idx < 0 or idx >= len(items):
                continue
            p = str(r.get("polarity", "")).lower()
            if p not in ("0", "1", "both"):
                continue
            _kind, it = items[idx]
            if it.get("polarity") != p:
                it["polarity"] = p
                changed += 1
        return changed''',
    '''        changed = 0
        for r in (data.get("revals") or []):
            if not isinstance(r, dict):
                continue
            try:
                idx = int(r.get("idx")) - 1
            except (TypeError, ValueError):
                continue
            if idx < 0 or idx >= len(items):
                continue
            p = str(r.get("polarity", "")).lower()
            if p not in ("0", "1", "both"):
                continue
            _kind, it = items[idx]
            # v1.21.15 [fixes17-A3] 写入 why 字段
            why = str(r.get("why", "")).strip()[:80]
            if why:
                it["polarity_why"] = why
            if it.get("polarity") != p:
                it["polarity"] = p
                changed += 1
        return changed''',
    "v1.21.15 [fixes17-A3] 写入 why 字段",
))

# ── B · 加 _polarity_why_diversity helper ──
PATCHES.append((
    "B · 加 _polarity_why_diversity",
    '''    # ---------- v1.21.3 [T2] why_position 多样性判据 ----------
    @staticmethod
    def _why_position_diversity(cands: List[dict]) -> float:''',
    '''    # ---------- v1.21.15 [fixes17] polarity_why 多样性判据 ----------
    @staticmethod
    def _polarity_why_diversity(cands: List[dict]) -> float:
        """polarity_why 的词汇多样性（0-1）。与 _why_position_diversity 同构。

        < 0.4 → 理由重复（判为真坍缩，保留旧警告）
        ≥ 0.4 → 理由多样（判为结构性一致）
        """
        texts = [str(c.get("polarity_why", "")) for c in cands
                 if c.get("polarity_why")]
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

    # ---------- v1.21.3 [T2] why_position 多样性判据 ----------
    @staticmethod
    def _why_position_diversity(cands: List[dict]) -> float:''',
    "v1.21.15 [fixes17] polarity_why 多样性判据",
))

# ── C1 · polarity_all_same 检测重写（同层也触发 + 多样性判据）──
PATCHES.append((
    "C1 · polarity_all_same 同层也触发 + 多样性判据",
    '''        # v1.21.14 [fixes16] 池极性全同检测
        pool_pols = [str(a.get("polarity", "")).strip()
                     for a in pool.amps if a.get("polarity")]
        pool_pols = [p for p in pool_pols if p in ("0", "1", "both")]
        if len(pool_pols) >= 3 and len(set(pool_pols)) == 1:
            flags.append(f"polarity_all_same({pool_pols[0]})")''',
    '''        # v1.21.15 [fixes17-C1] 池极性全同检测：同层也触发，加多样性判据
        #   "?" 是未判定状态，不参与
        pool_amps = [a for a in pool.amps
                     if str(a.get("polarity", "")).strip() in ("0", "1", "both")]
        pool_pols = [str(a.get("polarity", "")).strip() for a in pool_amps]
        if len(pool_pols) >= 3 and len(set(pool_pols)) == 1:
            div = self._polarity_why_diversity(pool_amps)
            if div >= 0.4:
                flags.append(f"polarity_all_same_structural({pool_pols[0]})")
            else:
                flags.append(f"polarity_all_same({pool_pols[0]})")''',
    "v1.21.15 [fixes17-C1]",
))

# ── C2 · _quality_verdict 分层 ──
PATCHES.append((
    "C2 · _quality_verdict 极性分层",
    '''        # v1.21.14 [fixes16] 极性全同
        pol_flags = [f for f in flags if f.startswith("polarity_all_same")]
        if pol_flags:
            return (f"池中 & 极性全同（{pol_flags[0]}）——"
                    f"可能本轮都偏一侧")
        return "、".join(flags)''',
    '''        # v1.21.15 [fixes17-C2] 极性分层
        pol_struct = [f for f in flags
                      if f.startswith("polarity_all_same_structural(")]
        pol_collapse = [f for f in flags
                        if f.startswith("polarity_all_same(")]
        if pol_struct:
            return (f"池极性全同（{pol_struct[0]}）但 why 多样——"
                    f"结构性一致，非坍缩")
        if pol_collapse:
            return (f"池极性全同（{pol_collapse[0]}）且 why 重复——"
                    f"可能真坍缩")
        return "、".join(flags)''',
    "v1.21.15 [fixes17-C2] 极性分层",
))

# ── V · 版本号 ──
PATCHES.append((
    "V · __version__ 升到 1.21.15",
    None,
    "__version__ = \"1.21.15\"",
    None,
))

VERSION_TARGET = "1.21.15"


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
        description="fixes17：极性中性占位 + why 多样性判据 · 生成新版本")
    ap.add_argument("target", help="源文件路径，例如 元DGTF-V1.21.14.py")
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