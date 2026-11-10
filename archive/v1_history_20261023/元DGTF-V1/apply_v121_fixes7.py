#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes7.py

修复 probe_no_target_covered 的误报（B 方案）：

  _probe_research 的 schema 加 covers 字段，让 LLM 用编号引用本层
  untouched 项；_quality_check 优先按 covers 判覆盖，字面相似度作兜底。

  P3 锚点唯一性：out.append(...) 那段在 4 个探针函数里都出现，改用
  _probe_research 独有的 sub_by_id 行作为定位上下文。

用法:
    python apply_v121_fixes7.py 元DGTF-V1.21.5.py --dry-run
    python apply_v121_fixes7.py 元DGTF-V1.21.5.py
"""
from __future__ import annotations
import argparse
import shutil
import sys
from pathlib import Path
from typing import List, Tuple

PATCHES: List[Tuple[str, str, str]] = []

# ── P1 · _probe_research system prompt 的 schema 加 covers
PATCHES.append((
    "P1 · _probe_research schema 加 covers 字段",
    '''        system = (
            "你是【探针 · 自问】阶段（研究层）。\\n"
            "你正在为回答【原始问题】而生发探针，并决定这一层「先处理什么、暂缓什么」。\\n"
            "探针从上面**没消化完的东西**里生发，但**必须指向原始问题**。\\n"
            f"{self.phase.probe_focus}\\n"
            "1. 生成 1-3 个探针，每个给 expected_gain（0.0-1.0）和 link（怎么带回去）\\n"
            "2. 推不动就让 probes 返回空数组——宁可空，不要凑数\\n"
            "3. engagements：**至少推进一件**。写你这层真正处理的子问题（用 sub_id）。\\n"
            "4. deferrals：暂缓的子问题。**必须给 revisit_condition**。\\n"
            "5. reconfirmations / resolutions：对【上一层的延迟债务】——\\n"
            "6. escalations：如果发现某个子问题**其实不可判定**，写在这里。\\n"
            "严格 JSON：\\n"
            '{"probes":[{"question":"≤60字","link":"≤40字","expected_gain":0.6}],'
            '"engagements":[{"sub_id":1,"how":"≤40字"}],'
            '"deferrals":[{"sub_id":3,"reason":"≤40字",'
            '"revisit_condition":"≤30字"}],'
            '"reconfirmations":[{"deferral_id":"d_001","reason":"≤30字"}],'
            '"resolutions":[{"deferral_id":"d_002","how":"≤40字"}],'
            '"escalations":[{"sub_id":5,"reason":"≤40字"}]}\\n'
            + ANTI_PRETTY
            + self._self_block()
        )''',
    '''        system = (
            "你是【探针 · 自问】阶段（研究层）。\\n"
            "你正在为回答【原始问题】而生发探针，并决定这一层「先处理什么、暂缓什么」。\\n"
            "探针从上面**没消化完的东西**里生发，但**必须指向原始问题**。\\n"
            f"{self.phase.probe_focus}\\n"
            "1. 生成 1-3 个探针，每个给 expected_gain（0.0-1.0）和 link（怎么带回去）\\n"
            "2. 每条探针必须用 covers 声明它碰了下方【本层未触及项】里的哪几项，\\n"
            "   用编号引用（如 [\\"T1\\", \\"T3\\"]）。一条都没碰就填 []。\\n"
            "   不要为了通过检查而乱填——covers 反映的是你这条探针的真实意图。\\n"
            "3. 推不动就让 probes 返回空数组——宁可空，不要凑数\\n"
            "4. engagements：**至少推进一件**。写你这层真正处理的子问题（用 sub_id）。\\n"
            "5. deferrals：暂缓的子问题。**必须给 revisit_condition**。\\n"
            "6. reconfirmations / resolutions：对【上一层的延迟债务】——\\n"
            "7. escalations：如果发现某个子问题**其实不可判定**，写在这里。\\n"
            "严格 JSON：\\n"
            '{"probes":[{"question":"≤60字","link":"≤40字",'
            '"expected_gain":0.6,"covers":["T1"]}],'
            '"engagements":[{"sub_id":1,"how":"≤40字"}],'
            '"deferrals":[{"sub_id":3,"reason":"≤40字",'
            '"revisit_condition":"≤30字"}],'
            '"reconfirmations":[{"deferral_id":"d_001","reason":"≤30字"}],'
            '"resolutions":[{"deferral_id":"d_002","how":"≤40字"}],'
            '"escalations":[{"sub_id":5,"reason":"≤40字"}]}\\n'
            + ANTI_PRETTY
            + self._self_block()
        )''',
))

# ── P2 · _probe_research user prompt 里给 untouched 编号
PATCHES.append((
    "P2 · _probe_research user prompt 编号 untouched",
    '''        user = (
            f"【原始问题 / 锚点】\\n{view.anchor}\\n\\n"
            f"【这一圈没消化完的】\\n" + ("\\n".join(residue) or "（无）") + "\\n\\n"
            f"【可判定子问题】\\n{subs_text}\\n\\n"
            f"【不可判定子问题】\\n{und_text}\\n\\n"
            f"【上一层的延迟债务】\\n{def_text}\\n\\n"
            f"【已有的探针（不要重复）】\\n{prior}"
        )
        if target_text:
            user += f"\\n\\n【可以碰的点（研究层：至少涉及其中一项）】\\n{target_text}"''',
    '''        user = (
            f"【原始问题 / 锚点】\\n{view.anchor}\\n\\n"
            f"【这一圈没消化完的】\\n" + ("\\n".join(residue) or "（无）") + "\\n\\n"
            f"【可判定子问题】\\n{subs_text}\\n\\n"
            f"【不可判定子问题】\\n{und_text}\\n\\n"
            f"【上一层的延迟债务】\\n{def_text}\\n\\n"
            f"【已有的探针（不要重复）】\\n{prior}"
        )
        # v1.21.5 [fixes7] 给本层 untouched 编号，供 covers 引用
        untouched_items = [str(u.get("desc", "")).strip()
                           for u in (view.untouched or [])
                           if str(u.get("desc", "")).strip()]
        if untouched_items:
            ut_lines = "\\n".join(
                f"  T{i+1}. {d}" for i, d in enumerate(untouched_items))
            user += ("\\n\\n【本层未触及项（covers 用编号引用）】\\n"
                     + ut_lines)
        if target_text:
            user += f"\\n\\n【可以碰的点（研究层：至少涉及其中一项）】\\n{target_text}"''',
))

# ── P3 · _probe_research 解析时读 covers（用 sub_by_id 作为唯一锚点）
PATCHES.append((
    "P3 · _probe_research 解析 covers（锚点已加 sub_by_id）",
    '''            if not q or len(q) < 6 or not link or gain < min_gain:
                continue
            out.append({"question": q, "link": link,
                        "expected_gain": round(gain, 2)})

        sub_by_id = {s.get("id"): s for s in pool.sub_questions}''',
    '''            if not q or len(q) < 6 or not link or gain < min_gain:
                continue
            # v1.21.5 [fixes7] 读取 covers（编号列表，如 ["T1","T3"]）
            covers_raw = p.get("covers") or []
            covers: List[str] = []
            if isinstance(covers_raw, list):
                for c in covers_raw:
                    s = str(c).strip()
                    if s:
                        covers.append(s[:40])
            out.append({"question": q, "link": link,
                        "expected_gain": round(gain, 2),
                        "covers": covers})

        sub_by_id = {s.get("id"): s for s in pool.sub_questions}''',
))

# ── P4 · _quality_check 优先用 covers 判覆盖
PATCHES.append((
    "P4 · _quality_check 用 covers 判覆盖",
    '''        if (self.entry == "1" and view.untouched and view.probes):
            touches = any(
                _similar(p.get("question", ""), u.get("desc", ""), 0.6)
                for p in view.probes for u in view.untouched)
            if not touches:
                flags.append("probe_no_target_covered")''',
    '''        if (self.entry == "1" and view.untouched and view.probes):
            # v1.21.5 [fixes7] 优先按 covers 判覆盖；covers 全空时退回字面相似度
            untouched_items = [str(u.get("desc", "")).strip()
                               for u in view.untouched
                               if str(u.get("desc", "")).strip()]
            has_touch = False
            covers_seen = False
            for p in view.probes:
                for c in (p.get("covers") or []):
                    c = str(c).strip()
                    if not c:
                        continue
                    covers_seen = True
                    m = re.match(r"^T?(\\d+)$", c)
                    if m:
                        idx = int(m.group(1)) - 1
                        if 0 <= idx < len(untouched_items):
                            has_touch = True
                            break
                    else:
                        if any(_similar(c, d, 0.7)
                               for d in untouched_items):
                            has_touch = True
                            break
                if has_touch:
                    break
            if not covers_seen:
                has_touch = any(
                    _similar(p.get("question", ""), u.get("desc", ""), 0.6)
                    for p in view.probes for u in view.untouched)
            if not has_touch:
                flags.append("probe_no_target_covered")''',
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
    ap = argparse.ArgumentParser(description="探针 covers 字段（B 方案）")
    ap.add_argument("target", nargs="?", default="元DGTF-V1.21.25.py")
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

    bak = path.with_suffix(path.suffix + ".bak7")
    shutil.copy2(path, bak)
    path.write_text(new_text, encoding="utf-8")

    print(f"\n已写回：{path}")
    print(f"已备份：{bak}")


if __name__ == "__main__":
    main()