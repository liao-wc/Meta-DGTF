#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_v121_fixes18.py · v1.21.16

极性可视化（不改机制，只加打印）：

  [V1] _re_evaluate_pool 返回值扩展为 (changed_count, details)
       details = [(idx, old_pol, new_pol, desc_snippet, why), ...]
       仅记录真正改变的条目

  [V2] run_layer 每圈开头打印池极性快照
       打印最后 N 条 & / 线头的 [pol] 状态

  [V3] 极性重估后打印移动详情
       每移动一条打印：[旧→新] desc（why）

生成策略：读源文件 → 写到新版本号文件，源文件不动。
"""
from __future__ import annotations
import argparse
import re
import sys
from pathlib import Path
from typing import List, Optional, Tuple

PATCHES: List[Tuple[str, str, str, Optional[str]]] = []

# ── V1a · _re_evaluate_pool 返回值扩展 ──
PATCHES.append((
    "V1a · _re_evaluate_pool 返回 (changed, details)",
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
    '''    def _re_evaluate_pool(self, entry: str, pool: Pool,
                          layer: int) -> Optional[Tuple[int, List[dict]]]:
        """v1.21 [P1-1] 极性重估。

        对池中最近 re_eval_recent_k 条 & 和线头重新判断 polarity。
        只更新字段，不移动、不删除条目。

        返回值（v1.21.16 [fixes18]）：
          None = 不适用（entry 非法或池为空）
          (-1, []) = LLM 调用或解析失败
          (n, details) = 正常完成，n=改变条数，
                        details=[{idx,old,new,desc,why}, ...]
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
    "v1.21.16 [fixes18]",
))

PATCHES.append((
    "V1b · _re_evaluate_pool 异常返回 (-1, [])",
    '''        except Exception as e:
            logger.warning("极性重估失败: %s", e)
            return -1''',
    '''        except Exception as e:
            logger.warning("极性重估失败: %s", e)
            return (-1, [])''',
    "return (-1, [])",
))

PATCHES.append((
    "V1c · _re_evaluate_pool 解析段返回 (changed, details)",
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
    '''        changed = 0
        details: List[dict] = []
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
            why = str(r.get("why", "")).strip()[:80]
            if why:
                it["polarity_why"] = why
            old_pol = str(it.get("polarity", "?"))
            if old_pol != p:
                it["polarity"] = p
                changed += 1
                details.append({
                    "idx": idx + 1,
                    "old": old_pol,
                    "new": p,
                    "desc": str(it.get("desc", ""))[:60],
                    "why": why,
                })
        return (changed, details)''',
    "return (changed, details)",
))

# ── V2a · run_layer 每圈开头打印池极性快照 ──
PATCHES.append((
    "V2a · run_layer 每圈开头打印池极性快照",
    '''                pool = self.pools[entry]
                snap_amps = [str(a.get("desc", "")) for a in pool.amps]
                snap_threads = [str(t.get("desc", "")) for t in pool.threads]''',
    '''                pool = self.pools[entry]
                snap_amps = [str(a.get("desc", "")) for a in pool.amps]
                snap_threads = [str(t.get("desc", "")) for t in pool.threads]
                # v1.21.16 [fixes18-V2] 每圈开头打印池极性快照
                self._print_polarity_snapshot(pool, entry, layer_no)''',
    "v1.21.16 [fixes18-V2]",
))

# ── V2b · 加 _print_polarity_snapshot 方法 ──
PATCHES.append((
    "V2b · 加 _print_polarity_snapshot",
    '''    def _plain_speak(self, text: str, original_question: str) -> str:''',
    '''    # ---------- v1.21.16 [fixes18-V2] 极性快照 ----------
    def _print_polarity_snapshot(self, pool: Pool, entry: str,
                                 layer_no: int) -> None:
        """打印池中最后 N 条 & / 线头的 [pol] 状态。"""
        if not self.verbose:
            return
        if not (pool.amps or pool.threads):
            return
        n = 5
        amps_tail = pool.amps[-n:]
        threads_tail = pool.threads[-n:]
        bits = []
        for a in amps_tail:
            pol = str(a.get("polarity") or "?").strip() or "?"
            desc = str(a.get("desc", ""))[:36]
            bits.append(f"      & [{pol}] {desc}")
        for t in threads_tail:
            pol = str(t.get("polarity") or "?").strip() or "?"
            desc = str(t.get("desc", ""))[:36]
            bits.append(f"      ... [{pol}] {desc}")
        if bits:
            n_unset = sum(1 for a in pool.amps
                          if str(a.get("polarity") or "?") == "?")
            n_total = len(pool.amps) + len(pool.threads)
            header = (f"   📋 池极性快照（{entry} 第 {layer_no} 圈，"
                      f"共 {n_total} 条，未判 {n_unset} 条）：")
            self.vp(header)
            for b in bits:
                self.vp(b)

    def _plain_speak(self, text: str, original_question: str) -> str:''',
    "v1.21.16 [fixes18-V2] 极性快照",
))

# ── V3 · 极性重估调用点适配新返回值 + 打印移动详情 ──
PATCHES.append((
    "V3 · 极性重估调用点适配 + 打印详情",
    '''                # v1.21 [P1-1] 极性重估
                # v1.21.14 [fixes16]：改为每圈跑；去掉 fixes15-B2 的"有新增才跑"；
                #                   加 _action_on 开关
                if _action_on(self.config, "re_evaluate_pool"):
                    re_eval_n = int(sp.get("re_eval_every_n", 1))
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
    '''                # v1.21 [P1-1] 极性重估
                # v1.21.14 [fixes16]：改为每圈跑；去掉 fixes15-B2 的"有新增才跑"；
                #                   加 _action_on 开关
                # v1.21.16 [fixes18-V3]：适配 (changed, details) 返回值 + 打印详情
                if _action_on(self.config, "re_evaluate_pool"):
                    re_eval_n = int(sp.get("re_eval_every_n", 1))
                    if re_eval_n > 0 and layer_no % re_eval_n == 0:
                        result = self._re_evaluate_pool(entry, pool, layer_no)
                        if result is None:
                            self.vp("   🔄 极性重估：不适用"
                                    "（池为空或条目不足）")
                        elif result[0] < 0:
                            self.vp("   🔄 极性重估：失败"
                                    "（LLM 调用失败，已记日志）")
                        elif result[0] == 0:
                            self.vp("   🔄 极性重估：无变化")
                        else:
                            changed, details = result
                            self.vp(f"   🔄 极性重估：移动 {changed} 条")
                            for d in details:
                                self.vp(f"      [{d['old']}→{d['new']}] "
                                        f"{d['desc']}"
                                        + (f"（{d['why']}）" if d['why'] else ""))''',
    "v1.21.16 [fixes18-V3]",
))

# ── V · 版本号 ──
PATCHES.append((
    "V · __version__ 升到 1.21.16",
    None,
    "__version__ = \"1.21.16\"",
    None,
))

VERSION_TARGET = "1.21.16"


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
        description="fixes18：极性可视化 · 生成新版本")
    ap.add_argument("target", help="源文件路径，例如 元DGTF-V1.21.15.py")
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