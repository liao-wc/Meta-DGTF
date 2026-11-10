#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF v1.21.38 patch 脚本

从 v1.21.37 生成 v1.21.38。

本次改动（v1.21.37 全跑暴露问题修复）：
  [fix-69] ing 复述检测扩到全部层：
           v1.21.37 只在 both/all 层检测，但修行/研究层的 ing
           也是 0 端 vs 1 端对撞，也会复述。上游文本改为
           "upstream_views + candidates"，全层通用。
  [fix-70] 候选后补检测改语义判据：
           v1.21.37 用数量比（view 候选 > 展开×1.5），抓不住
           "替换而非膨胀"。改为内容比对：view 候选里有多少条
           在展开产出里找不到匹配。比例 >= 0.5 时报警。
  [fix-71] streak 变化可见化：
           每次 self-check 后打印 streak 值、两个信号的状态、
           ing 复述率、可疑候选数，排查 v1.21.37 里
           "连续 2 圈"出现时机对不上的问题。

使用方法：
  python patch_v1_21_38.py --src 元DGTF-V1.21.37.py --dst 元DGTF-V1.21.38.py
  python patch_v1_21_38.py --src 元DGTF-V1.21.37.py --dst 元DGTF-V1.21.38.py --force
"""

import argparse
import sys
from pathlib import Path


PATCHES = [
    # ============================================================
    # 1. 版本号
    # ============================================================
    (
        "版本号",
        '''__version__ = "1.21.37"''',
        '''__version__ = "1.21.38"''',
        True,
    ),

    # ============================================================
    # 2. docstring 顶部加 v1.21.38 说明
    # ============================================================
    (
        "docstring-v1.21.38",
        '''v1.21.37 相对 v1.21.36 的改动（v1.21.36 全跑暴露问题修复）：''',
        '''v1.21.38 相对 v1.21.37 的改动（v1.21.37 全跑暴露问题修复）：

  [fix-69] ing 复述检测扩到全部层：
           v1.21.37 只在 both/all 层检测，但修行/研究层的 ing
           也是 0 端 vs 1 端对撞，也会复述。上游文本改为
           "upstream_views + candidates"，全层通用。
  [fix-70] 候选后补检测改语义判据：
           v1.21.37 用数量比（view 候选 > 展开×1.5），抓不住
           "替换而非膨胀"。改为内容比对：view 候选里有多少条
           在展开产出里找不到匹配。比例 >= 0.5 时报警。
  [fix-71] streak 变化可见化：
           每次 self-check 后打印 streak 值、两个信号的状态、
           ing 复述率、可疑候选数，排查 v1.21.37 里
           "连续 2 圈"出现时机对不上的问题。

v1.21.37 相对 v1.21.36 的改动（v1.21.36 全跑暴露问题修复）：''',
        True,
    ),

    # ============================================================
    # 3. [fix-69] 改写 _detect_ing_rephrase 签名
    # ============================================================
    (
        "fix-69-helper-signature",
        '''def _detect_ing_rephrase(ing_text: str,
                         upstream_views: List["View"]) -> Optional[float]:
    """v1.21.37 [fix-68] 检测 ing 输出是否复述了两端的话。

    返回复述率（0.0-1.0），无法检测时返回 None。
    原理：把 ing 输出切句，逐句与上游 view 的 manifest/collision
          做相似度比对，相似度 >= 0.75 算复述。
    """
    if not ing_text or not upstream_views:
        return None
    if ing_text.strip() in ("", "（此处未生）"):
        return None
    _sent_split = re.compile(r"[。！？\\n]+")
    ing_sents = [s.strip() for s in _sent_split.split(ing_text)
                 if len(s.strip()) >= 12]
    if len(ing_sents) < 3:
        return None
    upstream_sents: List[str] = []
    for v in upstream_views:
        text = ((getattr(v, "manifest", "") or "")
                + "\\n"
                + (getattr(v, "collision", "") or ""))
        for s in _sent_split.split(text):
            s = s.strip()
            if len(s) >= 12:
                upstream_sents.append(s)
    if not upstream_sents:
        return None
    hits = 0
    for s in ing_sents:
        if any(_similar(s, u, 0.75) for u in upstream_sents):
            hits += 1
    return hits / len(ing_sents)''',
        '''def _detect_ing_rephrase(ing_text: str,
                         upstream_texts: List[str]) -> Optional[float]:
    """v1.21.38 [fix-69] 检测 ing 输出是否复述了上游的话。

    返回复述率（0.0-1.0），无法检测时返回 None。
    原理：把 ing 输出切句，逐句与上游文本切句做相似度比对，
          相似度 >= 0.75 算复述。

    上游文本可以是 View 的 manifest/collision，也可以是候选的 desc。
    """
    if not ing_text or not upstream_texts:
        return None
    if ing_text.strip() in ("", "（此处未生）"):
        return None
    _sent_split = re.compile(r"[。！？\\n]+")
    ing_sents = [s.strip() for s in _sent_split.split(ing_text)
                 if len(s.strip()) >= 12]
    if len(ing_sents) < 3:
        return None
    upstream_sents: List[str] = []
    for t in upstream_texts:
        for s in _sent_split.split(str(t or "")):
            s = s.strip()
            if len(s) >= 12:
                upstream_sents.append(s)
    if not upstream_sents:
        return None
    hits = 0
    for s in ing_sents:
        if any(_similar(s, u, 0.75) for u in upstream_sents):
            hits += 1
    return hits / len(ing_sents)''',
        True,
    ),

    # ============================================================
    # 4. [fix-69] ing 复述检测扩到全部层
    # ============================================================
    (
        "fix-69-detect-all-layers",
        '''                view.collision = self._ing(candidates, inp, view.anchor, view)
                self.vp(f"   🔥 ing 输出 {len(view.collision)} 字")
                # v1.21.37 [fix-68] 直接检测 ing 是否复述两端
                if inp.upstream_views and self.entry in ("both", "all"):
                    _rr = _detect_ing_rephrase(
                        view.collision, inp.upstream_views)
                    if _rr is not None:
                        try:
                            view._ing_rephrase_ratio = _rr
                        except Exception:
                            pass
                        if _rr >= 0.5:
                            self.vp(f"   ⚠️ ing 复述率 {_rr:.0%}"
                                    f"（超过 0.5，直接检测）")''',
        '''                view.collision = self._ing(candidates, inp, view.anchor, view)
                self.vp(f"   🔥 ing 输出 {len(view.collision)} 字")
                # v1.21.38 [fix-69] ing 复述检测扩到全部层
                #   修行/研究层的 ing 也是 0 端 vs 1 端对撞，也会复述。
                #   上游文本 = upstream_views（both/all）+ candidates（全层）
                _upstream_texts: List[str] = []
                for _v in (inp.upstream_views or []):
                    _m = getattr(_v, "manifest", "") or ""
                    _c = getattr(_v, "collision", "") or ""
                    if _m:
                        _upstream_texts.append(_m)
                    if _c:
                        _upstream_texts.append(_c)
                for _c in (candidates or []):
                    _d = str(getattr(_c, "desc", "") or "").strip()
                    if _d:
                        _upstream_texts.append(_d)
                if _upstream_texts:
                    _rr = _detect_ing_rephrase(
                        view.collision, _upstream_texts)
                    if _rr is not None:
                        try:
                            view._ing_rephrase_ratio = _rr
                        except Exception:
                            pass
                        if _rr >= 0.5:
                            self.vp(f"   ⚠️ ing 复述率 {_rr:.0%}"
                                    f"（超过 0.5，直接检测）")''',
        True,
    ),

    # ============================================================
    # 5. [fix-70] 记录展开产出描述（不再记录数量）
    # ============================================================
    (
        "fix-70-record-descs",
        '''        # 第 2 步：阴阳展开
        candidates = self._expand(inp, pool, view.anchor)
        # v1.21.37 [fix-67] 记录展开产出，用于候选后补检测
        try:
            view._expanded_count = len(candidates)
        except Exception:
            pass''',
        '''        # 第 2 步：阴阳展开
        candidates = self._expand(inp, pool, view.anchor)
        # v1.21.38 [fix-70] 记录展开产出描述（用于语义级候选后补检测）
        try:
            view._expanded_descs = [
                str(getattr(c, "desc", "") or "").strip()
                for c in candidates
            ]
        except Exception:
            pass''',
        True,
    ),

    # ============================================================
    # 6. [fix-70] quality_check 语义级检测
    # ============================================================
    (
        "fix-70-quality-check",
        '''    def _quality_check(self, view: View, pool: Pool,
                       round_no: int = 0) -> List[str]:
        flags = []
        # v1.21.37 [fix-67] 候选后补检测
        _expanded = getattr(view, "_expanded_count", None)
        if _expanded is not None and view.candidates:
            if _expanded == 0:
                flags.append("candidates_backfilled(展开为0)")
            elif len(view.candidates) > _expanded * 1.5:
                _r = len(view.candidates) / _expanded
                flags.append(f"candidates_backfilled({_r:.0%})")
        # v1.21.37 [fix-68] ing 复述直接检测
        _ing_rr = getattr(view, "_ing_rephrase_ratio", 0.0)
        if _ing_rr >= 0.5:
            flags.append(f"ing_rephrased_direct({_ing_rr:.0%})")
        dims = ("position",)''',
        '''    def _quality_check(self, view: View, pool: Pool,
                       round_no: int = 0) -> List[str]:
        flags = []
        # v1.21.38 [fix-70] 候选后补检测（语义级：看内容，不看数量）
        #   旧判据用数量比，抓不住"内容替换而非数量膨胀"的情形。
        #   新判据：view 候选里有多少条在展开产出里找不到匹配。
        _expanded_descs = getattr(view, "_expanded_descs", None)
        if _expanded_descs is not None and view.candidates:
            if not _expanded_descs:
                flags.append("candidates_backfilled(展开为0)")
            else:
                _unmatched = 0
                _total = 0
                for c in view.candidates:
                    d = str(c.get("desc", "")).strip()
                    if not d:
                        continue
                    _total += 1
                    if not any(_similar(d, x, 0.75)
                               for x in _expanded_descs if x):
                        _unmatched += 1
                if _total > 0:
                    _r = _unmatched / _total
                    if _r >= 0.5:
                        flags.append(
                            f"candidates_backfilled({_r:.0%})")
        # v1.21.37 [fix-68] ing 复述直接检测
        _ing_rr = getattr(view, "_ing_rephrase_ratio", 0.0)
        if _ing_rr >= 0.5:
            flags.append(f"ing_rephrased_direct({_ing_rr:.0%})")
        dims = ("position",)''',
        True,
    ),

    # ============================================================
    # 7. [fix-71] streak 打印调试
    # ============================================================
    (
        "fix-71-streak-debug-print",
        '''            _sc_rephrase = (_sc.get("ing_rephrased")
                            and len(_sc_c) >= 6)
            _direct_rephrase = (getattr(view, "_ing_rephrase_ratio", 0.0)
                                >= 0.5)
            if _sc_rephrase or _direct_rephrase:
                self._rephrased_streak += 1
            else:
                self._rephrased_streak = 0''',
        '''            _sc_rephrase = (_sc.get("ing_rephrased")
                            and len(_sc_c) >= 6)
            _direct_rephrase = (getattr(view, "_ing_rephrase_ratio", 0.0)
                                >= 0.5)
            # v1.21.38 [fix-71] streak 变化可见化（排查累积逻辑）
            _rr_ratio = getattr(view, "_ing_rephrase_ratio", None)
            _rr_str = (f"{_rr_ratio:.0%}"
                       if _rr_ratio is not None else "n/a")
            if _sc_rephrase or _direct_rephrase:
                self._rephrased_streak += 1
            else:
                self._rephrased_streak = 0
            if getattr(self, "verbose", False):
                print(f"   🔬 rephrase streak={self._rephrased_streak}"
                      f" sc={_sc_rephrase}"
                      f" direct={_direct_rephrase}"
                      f" ing_rr={_rr_str}"
                      f" susp_c={len(_sc_c)}")''',
        True,
    ),

    # ============================================================
    # 8. [fix-70] run_layer 初始化 all_expanded_descs
    # ============================================================
    (
        "fix-70-cross-round-init",
        '''            views_per_round: List[dict] = []
            total_expanded: int = 0  # v1.21.37 [fix-67]''',
        '''            views_per_round: List[dict] = []
            all_expanded_descs: List[str] = []  # v1.21.38 [fix-70]''',
        True,
    ),

    # ============================================================
    # 9. [fix-70] run_layer 累计展开产出描述
    # ============================================================
    (
        "fix-70-cross-round-accumulate",
        '''                # v1.21.37 [fix-67] 跨圈累计展开产出
                try:
                    total_expanded += int(
                        getattr(view, "_expanded_count", 0) or 0)
                except Exception:
                    pass''',
        '''                # v1.21.38 [fix-70] 跨圈累计展开产出描述（去重）
                try:
                    for _d in (getattr(view, "_expanded_descs", None)
                               or []):
                        if _d and not any(_similar(_d, x, 0.85)
                                          for x in all_expanded_descs):
                            all_expanded_descs.append(_d)
                except Exception:
                    pass''',
        True,
    ),

    # ============================================================
    # 10. [fix-70] run_layer 写回累计的展开产出描述
    # ============================================================
    (
        "fix-70-cross-round-restore",
        '''                # v1.21.37 [fix-67] 保留跨圈累计的展开产出
                try:
                    view._expanded_count = total_expanded
                except Exception:
                    pass''',
        '''                # v1.21.38 [fix-70] 保留跨圈累计的展开产出描述
                try:
                    view._expanded_descs = list(all_expanded_descs)
                except Exception:
                    pass''',
        True,
    ),
]


def apply_patch(src, patches):
    applied = []
    failed = []
    for name, old, new, required in patches:
        cnt = src.count(old)
        if cnt == 0:
            if required:
                failed.append((name, "old 串未找到"))
            continue
        if cnt > 1:
            failed.append((name, f"old 串出现 {cnt} 次（应为 1 次）"))
            continue
        src = src.replace(old, new, 1)
        applied.append(name)
    return src, applied, failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True,
                    help="源文件（v1.21.37）")
    ap.add_argument("--dst", required=True,
                    help="输出文件（v1.21.38）")
    ap.add_argument("--force", action="store_true",
                    help="目标文件已存在时也覆盖")
    args = ap.parse_args()

    src_path = Path(args.src)
    dst_path = Path(args.dst)

    if not src_path.exists():
        print(f"[X] 源文件不存在：{src_path}")
        sys.exit(1)
    if dst_path.exists() and not args.force:
        print(f"[X] 目标文件已存在：{dst_path}")
        print("    加 --force 覆盖，或换一个目标名。")
        sys.exit(1)

    src = src_path.read_text(encoding="utf-8")
    new_src, applied, failed = apply_patch(src, PATCHES)

    if failed:
        print(f"[X] {len(failed)} 处失败，未写入任何改动：")
        for name, why in failed:
            print(f"    - {name}：{why}")
        print()
        print("请检查源文件是否是 v1.21.37。")
        sys.exit(1)

    dst_path.write_text(new_src, encoding="utf-8")
    print(f"[OK] 已应用 {len(applied)} 处改动：")
    for name in applied:
        print(f"    - {name}")
    print(f"\n[OK] 已写出：{dst_path}")
    print(f"\n下一步建议：")
    print(f"  python -m py_compile {dst_path}")
    print(f"  （若无输出即语法通过，然后可以跑一轮验证）")


if __name__ == "__main__":
    main()