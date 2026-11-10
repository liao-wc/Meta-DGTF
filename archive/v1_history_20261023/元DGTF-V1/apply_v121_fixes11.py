#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes11.py · v1.21.9

消除三处 LLM 失败静默。

  [A] _re_evaluate_pool 返回值语义扩展
      当前返回 int，0 混合了「不适用 / 池空 / LLM 失败 / 无变化」四种情况。
      改为 Optional[int]：
        None = 不适用（entry 非法或池为空）
        -1   = LLM 调用或解析失败
        >= 0 = 正常完成，值为极性改变的条数
      调用点分别打印四种状态。

  [B] _expand 异常时打印
      _expand_from_question 与 _expand_from_views 的 except 只
      logger.warning，屏上无声。改为再 self.vp 一行 ✗ 提示。

  [C] _he 异常上抛
      _he 内部捕获 LLM 异常后 return 空四元组，外层 try/except 捕不到，
      失败不留痕。改为 raise，让 DGTF.run 的 except 捕获并 add_error。

  [D] __version__ 升到 "1.21.9"

生成策略：读源文件 → 写到新版本号文件，源文件不动。

用法:
    python apply_v121_fixes11.py 元DGTF-V1.21.8.py --dry-run
    python apply_v121_fixes11.py 元DGTF-V1.21.8.py
    # 生成 元DGTF-V1.21.9.py
"""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple

PATCHES: List[Tuple[str, str, str, Optional[str]]] = []

# ── A-1 · _re_evaluate_pool 签名与返回值
PATCHES.append((
    "A-1 · _re_evaluate_pool 返回 Optional[int]",
    '''    def _re_evaluate_pool(self, entry: str, pool: Pool, layer: int) -> int:
        """v1.21 [P1-1] 极性重估。

        对池中最近 re_eval_recent_k 条 & 和线头重新判断 polarity。
        只更新字段，不移动、不删除条目。返回极性改变的条数。
        """
        if entry not in _ENTRIES:
            return 0
        k = int(self.config.get("spiral", {}).get("re_eval_recent_k", 10))
        items: List[Tuple[str, dict]] = []
        for it in pool.amps[-k:]:
            items.append(("amp", it))
        for it in pool.threads[-k:]:
            items.append(("thread", it))
        if not items:
            return 0''',
    '''    def _re_evaluate_pool(self, entry: str, pool: Pool,
                          layer: int) -> Optional[int]:
        """v1.21 [P1-1] 极性重估。

        对池中最近 re_eval_recent_k 条 & 和线头重新判断 polarity。
        只更新字段，不移动、不删除条目。

        返回值（v1.21.9 起）：
          None = 不适用（entry 非法或池为空）
          -1   = LLM 调用或解析失败
          >= 0 = 正常完成，值为极性改变的条数
        """
        if entry not in _ENTRIES:
            return None
        k = int(self.config.get("spiral", {}).get("re_eval_recent_k", 10))
        items: List[Tuple[str, dict]] = []
        for it in pool.amps[-k:]:
            items.append(("amp", it))
        for it in pool.threads[-k:]:
            items.append(("thread", it))
        if not items:
            return None''',
    None,
))

# ── A-2 · _re_evaluate_pool 异常返回 -1
PATCHES.append((
    "A-2 · _re_evaluate_pool 异常返回 -1",
    '''        try:
            raw = self.llm.call(system, lines, 0.3, 900, json_mode=True)
            data = self.llm.parse_json(raw) or {}
        except Exception as e:
            logger.warning("极性重估失败: %s", e)
            return 0''',
    '''        try:
            raw = self.llm.call(system, lines, 0.3, 900, json_mode=True)
            data = self.llm.parse_json(raw) or {}
        except Exception as e:
            logger.warning("极性重估失败: %s", e)
            return -1''',
    None,
))

# ── A-3 · 调用点分四种打印
PATCHES.append((
    "A-3 · 极性重估调用点分四种打印",
    '''                re_eval_n = int(sp.get("re_eval_every_n", 2))
                if re_eval_n > 0 and layer_no % re_eval_n == 0:
                    moved = self._re_evaluate_pool(entry, pool, layer_no)
                    if moved > 0:
                        self.vp(f"   🔄 极性重估：移动 {moved} 条")''',
    '''                re_eval_n = int(sp.get("re_eval_every_n", 2))
                if re_eval_n > 0 and layer_no % re_eval_n == 0:
                    moved = self._re_evaluate_pool(entry, pool, layer_no)
                    if moved is None:
                        self.vp("   🔄 极性重估：不适用"
                                "（池为空或条目不足）")
                    elif moved < 0:
                        self.vp("   🔄 极性重估：失败"
                                "（LLM 调用失败，已记日志）")
                    elif moved == 0:
                        self.vp("   🔄 极性重估：无变化")
                    else:
                        self.vp(f"   🔄 极性重估：移动 {moved} 条")''',
    None,
))

# ── B-1 · _expand_from_question 异常提示
PATCHES.append((
    "B-1 · _expand_from_question 异常时 vp",
    '''            try:
                raw = self.llm.call(prompt, user, 0.9, 1500)
            except Exception as e:
                logger.warning("展开失败: %s", e)
                continue''',
    '''            try:
                raw = self.llm.call(prompt, user, 0.9, 1500)
            except Exception as e:
                logger.warning("展开失败: %s", e)
                self.vp(f"   ✗ {label}展开失败：{e}")
                continue''',
    "✗ {label}展开失败",
))


# ── C-1 · _he 异常上抛
PATCHES.append((
    "C-1 · _he 异常 raise 给外层",
    '''        try:
            raw = self.llm.call(system, user, 0.3, 2500, json_mode=True)
        except Exception as e:
            logger.warning("& 失败: %s", e)
            return [], [], [], {}''',
    '''        try:
            raw = self.llm.call(system, user, 0.3, 2500, json_mode=True)
        except Exception as e:
            logger.warning("& 失败: %s", e)
            # v1.21.9 [fixes11-C] 不再内部消化，抛给外层
            # DGTF.run 的 try/except 会捕获并 view.add_error 留痕
            raise''',
    "v1.21.9 [fixes11-C] 不再内部消化",
))

# ── D · 版本号
PATCHES.append((
    "D · __version__ 升到 1.21.9",
    '''__version__ = "1.21.8"''',
    '''__version__ = "1.21.9"''',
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
        description="fixes11：消除三处静默 · 生成新版本文件（不覆盖源文件）")
    ap.add_argument("target",
                    help="源文件路径，例如 元DGTF-V1.21.8.py")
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
          '--rounds "0:2,1:2"')
    print("\n期望：")
    print("  · 每层第 2 圈："
          "`🔄 极性重估：无变化` 或 `移动 N 条`（不再静默）")
    print("  · 若 LLM 失败：`🔄 极性重估：失败（LLM 调用失败，已记日志）`")
    print("  · 若展开失败：`✗ 阴展开失败：...` 或 `✗ 阳展开失败：...`")
    print("  · 若 & 沉淀失败：`✗ & 失败：...` 与 view 渲染末尾的失败记录")


if __name__ == "__main__":
    main()