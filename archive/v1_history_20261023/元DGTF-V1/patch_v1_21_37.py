#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF v1.21.37 patch 脚本

从 v1.21.36 生成 v1.21.37。

本次改动（v1.21.36 全跑暴露问题修复）：
  [fix-66] self-check 每圈必跑：
           不再依赖 quality_flags 非空。
           理由：候选后补、ing 复述不触发 quality_flags，但它们是质量问题；
                 [fix-64] 的 streak 累积依赖 self-check 每圈都跑。
  [fix-67] 候选后补检测：
           view 里实际候选数 > 展开产出数 × 1.5 时，
           打质量线索 candidates_backfilled。
  [fix-68] ing 复述直接检测：
           ing 输出切句后与上游 view 逐句比对，
           复述率 >= 0.5 时打质量线索 ing_rephrased_direct。
  [fix-64 修正] streak 累积兼容 fix-68 的直接检测。

使用方法：
  python patch_v1_21_37.py --src 元DGTF-V1.21.36.py --dst 元DGTF-V1.21.37.py
  python patch_v1_21_37.py --src 元DGTF-V1.21.36.py --dst 元DGTF-V1.21.37.py --force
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
        '''__version__ = "1.21.36"''',
        '''__version__ = "1.21.37"''',
        True,
    ),

    # ============================================================
    # 2. docstring 顶部加 v1.21.37 说明
    # ============================================================
    (
        "docstring-v1.21.37",
        '''v1.21.36 相对 v1.21.35 的改动（v1.21.35 全跑暴露问题修复）：''',
        '''v1.21.37 相对 v1.21.36 的改动（v1.21.36 全跑暴露问题修复）：

  [fix-66] self-check 每圈必跑：
           不再依赖 quality_flags 非空。
           理由：候选后补、ing 复述不触发 quality_flags；
                 [fix-64] 的 streak 累积依赖 self-check 每圈都跑。
  [fix-67] 候选后补检测：
           view 里实际候选数 > 展开产出数 × 1.5 时，
           打质量线索 candidates_backfilled。
  [fix-68] ing 复述直接检测：
           ing 输出切句后与上游 view 逐句比对，
           复述率 >= 0.5 时打质量线索 ing_rephrased_direct。
  [fix-64 修正] streak 累积兼容 fix-68 的直接检测。

v1.21.36 相对 v1.21.35 的改动（v1.21.35 全跑暴露问题修复）：''',
        True,
    ),

    # ============================================================
    # 3. [fix-66] self-check 每圈必跑
    # ============================================================
    (
        "fix-66-self-check-always",
        '''        # self-check（仅在 quality_flags 非空时）
        if (_action_on(self.config, "self_check")
                and view.quality_flags):
            view.self_check = self._self_check(view)
            if view.self_check.get("notes"):
                self.vp(f"   🔍 self-check: {view.self_check['notes']}")''',
        '''        # self-check（v1.21.37 [fix-66] 每圈必跑，不再依赖 quality_flags）
        # 理由：候选后补、ing 复述不触发 quality_flags，但它们是质量问题；
        #       [fix-64] 的 streak 累积依赖 self-check 每圈都跑。
        if _action_on(self.config, "self_check"):
            view.self_check = self._self_check(view)
            if view.self_check.get("notes"):
                self.vp(f"   🔍 self-check: {view.self_check['notes']}")''',
        True,
    ),

    # ============================================================
    # 4. [fix-67] 展开后记录 expanded_count
    # ============================================================
    (
        "fix-67-expand-count",
        '''        # 第 2 步：阴阳展开
        candidates = self._expand(inp, pool, view.anchor)
        self.vp(f"   📋 展开候选 {len(candidates)} 条")
        if not candidates:
            self.vp("   ⚠️ 本次未展开出候选——这不是失败，是此处未生")''',
        '''        # 第 2 步：阴阳展开
        candidates = self._expand(inp, pool, view.anchor)
        # v1.21.37 [fix-67] 记录展开产出，用于候选后补检测
        try:
            view._expanded_count = len(candidates)
        except Exception:
            pass
        self.vp(f"   📋 展开候选 {len(candidates)} 条")
        if not candidates:
            self.vp("   ⚠️ 本次未展开出候选——这不是失败，是此处未生")''',
        True,
    ),

    # ============================================================
    # 5. [fix-68] ing 之后直接检测复述
    # ============================================================
    (
        "fix-68-detect-rephrase",
        '''                view.collision = self._ing(candidates, inp, view.anchor, view)
                self.vp(f"   🔥 ing 输出 {len(view.collision)} 字")''',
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
        True,
    ),

    # ============================================================
    # 6. [fix-67]/[fix-68] quality_check 里加新检测
    # ============================================================
    (
        "fix-67-68-quality-check",
        '''    def _quality_check(self, view: View, pool: Pool,
                       round_no: int = 0) -> List[str]:
        flags = []
        dims = ("position",)''',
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
        True,
    ),

    # ============================================================
    # 7. [fix-67]/[fix-68] verdict 优先处理新线索
    # ============================================================
    (
        "fix-67-68-verdict",
        '''    def _quality_verdict(self, flags: List[str]) -> str:
        if not flags:
            return "判断正常，无质量线索"
        has = lambda *ks: any(k in f for f in flags for k in ks)
        collapse = [f for f in flags if f.endswith("_all_same")]''',
        '''    def _quality_verdict(self, flags: List[str]) -> str:
        if not flags:
            return "判断正常，无质量线索"
        has = lambda *ks: any(k in f for f in flags for k in ks)
        # v1.21.37 [fix-67] / [fix-68] 新线索优先
        _bf = [f for f in flags
               if f.startswith("candidates_backfilled")]
        _ir = [f for f in flags
               if f.startswith("ing_rephrased_direct")]
        if _bf or _ir:
            _parts = []
            if _bf:
                _parts.append(f"候选后补（{_bf[0]}）")
            if _ir:
                _parts.append(f"ing 复述（{_ir[0]}）")
            return "；".join(_parts)
        collapse = [f for f in flags if f.endswith("_all_same")]''',
        True,
    ),

    # ============================================================
    # 8. [fix-64 修正] streak 累积兼容 fix-68
    # ============================================================
    (
        "fix-64-rephrase-streak",
        '''            # v1.21.36 [fix-64] 反复复述视为 idle
            if _sc.get("ing_rephrased") and len(_sc_c) >= 6:
                self._rephrased_streak += 1
            else:
                self._rephrased_streak = 0''',
        '''            # v1.21.36 [fix-64] 反复复述视为 idle
            # v1.21.37 [fix-64 修正] 兼容 fix-68 的直接检测
            _sc_rephrase = (_sc.get("ing_rephrased")
                            and len(_sc_c) >= 6)
            _direct_rephrase = (getattr(view, "_ing_rephrase_ratio", 0.0)
                                >= 0.5)
            if _sc_rephrase or _direct_rephrase:
                self._rephrased_streak += 1
            else:
                self._rephrased_streak = 0''',
        True,
    ),

    # ============================================================
    # 9. [fix-67] run_layer 里初始化 total_expanded
    # ============================================================
    (
        "fix-67-cross-round-init",
        '''            all_rehashed: List[dict] = []
            all_dec_products: List[dict] = []
            all_und_products: List[dict] = []
            views_per_round: List[dict] = []''',
        '''            all_rehashed: List[dict] = []
            all_dec_products: List[dict] = []
            all_und_products: List[dict] = []
            views_per_round: List[dict] = []
            total_expanded: int = 0  # v1.21.37 [fix-67]''',
        True,
    ),

    # ============================================================
    # 10. [fix-67] 每圈累计 expanded_count
    # ============================================================
    (
        "fix-67-cross-round-accumulate",
        '''                view = dg.run(inp)
                view.rounds_run = layer_no
                roles_hist.append(role)''',
        '''                view = dg.run(inp)
                view.rounds_run = layer_no
                # v1.21.37 [fix-67] 跨圈累计展开产出
                try:
                    total_expanded += int(
                        getattr(view, "_expanded_count", 0) or 0)
                except Exception:
                    pass
                roles_hist.append(role)''',
        True,
    ),

    # ============================================================
    # 11. [fix-67] 跨圈合并后把累计值写回 view
    # ============================================================
    (
        "fix-67-cross-round-restore",
        '''                if all_candidates:
                    view.candidates = all_candidates
                if all_amps:''',
        '''                if all_candidates:
                    view.candidates = all_candidates
                # v1.21.37 [fix-67] 保留跨圈累计的展开产出
                try:
                    view._expanded_count = total_expanded
                except Exception:
                    pass
                if all_amps:''',
        True,
    ),

    # ============================================================
    # 12. [fix-68] 新增 _detect_ing_rephrase 辅助函数
    # ============================================================
    (
        "fix-68-new-helper",
        '''def _overlap_coef(a: str, b: str, top_n: int = 8) -> float:''',
        r'''def _detect_ing_rephrase(ing_text: str,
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
    _sent_split = re.compile(r"[。！？\n]+")
    ing_sents = [s.strip() for s in _sent_split.split(ing_text)
                 if len(s.strip()) >= 12]
    if len(ing_sents) < 3:
        return None
    upstream_sents: List[str] = []
    for v in upstream_views:
        text = ((getattr(v, "manifest", "") or "")
                + "\n"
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
    return hits / len(ing_sents)


def _overlap_coef(a: str, b: str, top_n: int = 8) -> float:''',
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
                    help="源文件（v1.21.36）")
    ap.add_argument("--dst", required=True,
                    help="输出文件（v1.21.37）")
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
        print("请检查源文件是否是 v1.21.36。")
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