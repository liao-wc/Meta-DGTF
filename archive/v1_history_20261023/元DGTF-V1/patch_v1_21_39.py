#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF v1.21.39 patch 脚本

从 v1.21.38 生成 v1.21.39。

本次改动（v1.21.38 全跑暴露问题修复）：
  [fix-72] 元层 ing 复述直接判 idle：
           元层 ing 是"整体 vs 局部"对撞，复述是常态；
           v1.21.38 里元层第 8 圈 ing 复述率 57% 被 fix-69 抓到，
           但仍走了 streak 累积路径。改为：元层直接判 idle，
           不累积 streak（元层不需要"连续 2 圈"这个判据）。
  [fix-70 v2] 候选后补语义检测：
           v1.21.38 用 _similar 阈值 0.75 太严，一次没触发；
           self-check 反复判"后补"，代码抓不到。
           改：阈值 0.75 → 0.60。
  [fix-70 v2] self-check 联动：
           self-check 是语义判断，比 _similar 相似度更准。
           可疑候选 >= 6 时直接追加 candidates_backfilled。
  [fix-73] 自然安住前检查未深入方向：
           v1.21.38 里 soft_max 后"产物相似"直接停，
           可能漏掉 untouched 里还有未深入的方向。
           改：先检查 view.untouched(source=judge) 是否都被
           probes.covers 覆盖；有漏项时先不停，最多多跑一轮。
  [fix-74] all_extra_rounds 2 → 1：
           元层多跑的 2 圈收益递减（v1.21.38 观察），改 1。
  [fix-62 v2] _all_settle_streak < 2 → < 1：
           只有 unsettled 真正下降那一圈才推迟停止；
           一旦出现不下降，立即不再推迟。

使用方法：
  python patch_v1_21_39.py --src 元DGTF-V1.21.38.py --dst 元DGTF-V1.21.39.py
  python patch_v1_21_39.py --src 元DGTF-V1.21.38.py --dst 元DGTF-V1.21.39.py --force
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
        '''__version__ = "1.21.38"''',
        '''__version__ = "1.21.39"''',
        True,
    ),

    # ============================================================
    # 2. docstring 顶部加 v1.21.39 说明
    # ============================================================
    (
        "docstring-v1.21.39",
        '''v1.21.38 相对 v1.21.37 的改动（v1.21.37 全跑暴露问题修复）：''',
        '''v1.21.39 相对 v1.21.38 的改动（v1.21.38 全跑暴露问题修复）：

  [fix-72] 元层 ing 复述直接判 idle：
           元层 ing 是"整体 vs 局部"对撞，复述是常态；
           改为元层直接判 idle，不累积 streak。
  [fix-70 v2] 候选后补语义检测（阈值 0.75 → 0.60）：
           v1.21.38 阈值太严，一次没触发；
           self-check 反复判"后补"，代码抓不到。
  [fix-70 v2] self-check 联动：
           self-check 是语义判断，比 _similar 相似度更准；
           可疑候选 >= 6 时直接追加 candidates_backfilled。
  [fix-73] 自然安住前检查未深入方向：
           soft_max 后"产物相似"直接停，可能漏掉 untouched
           里还有未深入的方向。改：先检查 view.untouched
           (source=judge) 是否都被 probes.covers 覆盖；
           有漏项时先不停，最多多跑一轮。
  [fix-74] all_extra_rounds 2 → 1：
           元层多跑的 2 圈收益递减，改 1。
  [fix-62 v2] _all_settle_streak < 2 → < 1：
           只有 unsettled 真正下降那一圈才推迟停止；
           一旦出现不下降，立即不再推迟。

v1.21.38 相对 v1.21.37 的改动（v1.21.37 全跑暴露问题修复）：''',
        True,
    ),

    # ============================================================
    # 3. [fix-72] streak 逻辑：元层直接判 idle
    # ============================================================
    (
        "fix-72-meta-idle",
        '''            # v1.21.36 [fix-64] 反复复述视为 idle
            # v1.21.37 [fix-64 修正] 兼容 fix-68 的直接检测
            _sc_rephrase = (_sc.get("ing_rephrased")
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
                      f" susp_c={len(_sc_c)}")
            if self._rephrased_streak >= 2:
                view.idle = True
                if getattr(self, "verbose", False):
                    print(f"   ⏸ self-check 反复复述"
                          f"（连续 {self._rephrased_streak} 圈），"
                          f"标记为空转")''',
        '''            # v1.21.36 [fix-64] 反复复述视为 idle
            # v1.21.37 [fix-64 修正] 兼容 fix-68 的直接检测
            # v1.21.39 [fix-72] 元层 ing 复述直接判 idle（不累积 streak）
            _sc_rephrase = (_sc.get("ing_rephrased")
                            and len(_sc_c) >= 6)
            _direct_rephrase = (getattr(view, "_ing_rephrase_ratio", 0.0)
                                >= 0.5)
            # v1.21.38 [fix-71] streak 变化可见化（排查累积逻辑）
            _rr_ratio = getattr(view, "_ing_rephrase_ratio", None)
            _rr_str = (f"{_rr_ratio:.0%}"
                       if _rr_ratio is not None else "n/a")
            _is_meta = (entry == "all")
            if _is_meta and _direct_rephrase:
                # 元层 ing 是整体 vs 局部对撞，复述是常态；
                # 直接判 idle，不累积 streak。
                view.idle = True
                self._rephrased_streak = 0
                if getattr(self, "verbose", False):
                    print(f"   ⏸ [fix-72] 元层 ing 复述直接判 idle"
                          f"（ing_rr={_rr_str}），不累积 streak")
            else:
                if _sc_rephrase or _direct_rephrase:
                    self._rephrased_streak += 1
                else:
                    self._rephrased_streak = 0
                if getattr(self, "verbose", False):
                    print(f"   🔬 rephrase streak={self._rephrased_streak}"
                          f" sc={_sc_rephrase}"
                          f" direct={_direct_rephrase}"
                          f" ing_rr={_rr_str}"
                          f" susp_c={len(_sc_c)}")
                if self._rephrased_streak >= 2:
                    view.idle = True
                    if getattr(self, "verbose", False):
                        print(f"   ⏸ self-check 反复复述"
                              f"（连续 {self._rephrased_streak} 圈），"
                              f"标记为空转")''',
        True,
    ),

    # ============================================================
    # 4. [fix-70 v2] 阈值 0.75 → 0.60
    # ============================================================
    (
        "fix-70-v2-threshold",
        '''                for c in view.candidates:
                    d = str(c.get("desc", "")).strip()
                    if not d:
                        continue
                    _total += 1
                    if not any(_similar(d, x, 0.75)
                               for x in _expanded_descs if x):
                        _unmatched += 1''',
        '''                for c in view.candidates:
                    d = str(c.get("desc", "")).strip()
                    if not d:
                        continue
                    _total += 1
                    # v1.21.39 [fix-70 v2] 阈值 0.75 → 0.60
                    #   0.75 太严：换措辞的"同一件事"抓不到。
                    if not any(_similar(d, x, 0.60)
                               for x in _expanded_descs if x):
                        _unmatched += 1''',
        True,
    ),

    # ============================================================
    # 5. [fix-70 v2] self-check 联动
    # ============================================================
    (
        "fix-70-v2-selfcheck-link",
        '''        # self-check（v1.21.37 [fix-66] 每圈必跑，不再依赖 quality_flags）
        # 理由：候选后补、ing 复述不触发 quality_flags，但它们是质量问题；
        #       [fix-64] 的 streak 累积依赖 self-check 每圈都跑。
        if _action_on(self.config, "self_check"):
            view.self_check = self._self_check(view)
            if view.self_check.get("notes"):
                self.vp(f"   🔍 self-check: {view.self_check['notes']}")''',
        '''        # self-check（v1.21.37 [fix-66] 每圈必跑，不再依赖 quality_flags）
        # 理由：候选后补、ing 复述不触发 quality_flags，但它们是质量问题；
        #       [fix-64] 的 streak 累积依赖 self-check 每圈都跑。
        if _action_on(self.config, "self_check"):
            view.self_check = self._self_check(view)
            if view.self_check.get("notes"):
                self.vp(f"   🔍 self-check: {view.self_check['notes']}")
            # v1.21.39 [fix-70 v2] self-check 联动：
            #   self-check 是语义判断，比 _similar 相似度更准。
            #   可疑候选 >= 6 时直接追加 candidates_backfilled。
            _sc_c_list = view.self_check.get("suspicious_candidates") or []
            if len(_sc_c_list) >= 6:
                if not any("candidates_backfilled" in f
                           for f in view.quality_flags):
                    view.quality_flags.append(
                        f"candidates_backfilled(sc:{len(_sc_c_list)})")
                    view.quality_verdict = self._quality_verdict(
                        view.quality_flags)
                    self.vp(f"   ⚑ [self-check 联动] 可疑候选 "
                            f"{len(_sc_c_list)} >= 6，"
                            f"追加 candidates_backfilled")''',
        True,
    ),

    # ============================================================
    # 6. [fix-73] __init__ 加 _uncovered_streak
    # ============================================================
    (
        "fix-73-init-streak",
        '''        # v1.21.36 [fix-64] self-check 反复复述计数
        self._rephrased_streak = 0''',
        '''        # v1.21.36 [fix-64] self-check 反复复述计数
        self._rephrased_streak = 0
        # v1.21.39 [fix-73] 未深入方向连续未消计数
        self._uncovered_streak = 0''',
        True,
    ),

    # ============================================================
    # 7. [fix-73] 加辅助方法 _check_uncovered_directions
    # ============================================================
    (
        "fix-73-helper",
        '''    # ============================================================
    # v1.21.29 [重构] 辅助：从 View 判断是否有产物
    # ============================================================
    @staticmethod
    def _has_pool_content_view(view: Optional[View]) -> bool:''',
        '''    # ============================================================
    # v1.21.39 [fix-73] 未深入方向检测
    # ============================================================
    @staticmethod
    def _check_uncovered_directions(view: View) -> List[str]:
        """检查这一圈 untouched 里有没有未被探针 covers 覆盖的方向。

        只看 source=judge 的 untouched（anchor 的可能是空话）。
        返回未覆盖的 desc 列表；空表示全覆盖。
        """
        untouched = [
            u for u in (view.untouched or [])
            if u.get("source") == "judge"
            and str(u.get("desc", "")).strip()
        ]
        if not untouched:
            return []
        covered: set = set()
        probes = view.probes or []
        for p in probes:
            for c in (p.get("covers") or []):
                c_str = str(c).strip()
                if not c_str:
                    continue
                m = re.match(r"^T?(\\d+)$", c_str)
                if m:
                    idx = int(m.group(1)) - 1
                    if 0 <= idx < len(untouched):
                        covered.add(idx)
                else:
                    for i, u in enumerate(untouched):
                        if _similar(c_str, u.get("desc", ""), 0.7):
                            covered.add(i)
            q = str(p.get("question", "")).strip()
            if q:
                for i, u in enumerate(untouched):
                    if _similar(q, u.get("desc", ""), 0.6):
                        covered.add(i)
        missing = []
        for i, u in enumerate(untouched):
            if i not in covered:
                missing.append(str(u.get("desc", ""))[:60])
        return missing

    # ============================================================
    # v1.21.29 [重构] 辅助：从 View 判断是否有产物
    # ============================================================
    @staticmethod
    def _has_pool_content_view(view: Optional[View]) -> bool:''',
        True,
    ),

    # ============================================================
    # 8. [fix-73] 改软最大自然安住判据
    # ============================================================
    (
        "fix-73-natural-rest",
        '''                # 软最大后自然安住
                if rounds_n > 1 and layer_no >= soft_max:
                    product = view.manifest or ""
                    if (prev_product and product
                            and _similar(prev_product, product, sim_thr)):
                        stop_reasons.append("产物相似度高，自然安住")
                    else:
                        if entry == "both":
                            stable = [s for s in self.pools[entry].duel_suspensions
                                      if s.get("status") == "stable"]
                        else:
                            stable = [s for s in self.pools[entry].suspensions
                                      if s.get("status") == "stable"]
                        if len(stable) >= stable_need:
                            stop_reasons.append("悬置决定稳定，自然安住")''',
        '''                # 软最大后自然安住
                if rounds_n > 1 and layer_no >= soft_max:
                    product = view.manifest or ""
                    if (prev_product and product
                            and _similar(prev_product, product, sim_thr)):
                        # v1.21.39 [fix-73] 先检查有没有漏掉的深入方向
                        _missed = self._check_uncovered_directions(view)
                        if _missed:
                            self._uncovered_streak += 1
                            if self._uncovered_streak < 2:
                                self.vp(
                                    f"   ⚠️ [fix-73] 产物相似，但仍有"
                                    f"{len(_missed)} 条未深入方向"
                                    f"（第 {self._uncovered_streak} 次），"
                                    f"先不自然安住")
                                for _m in _missed[:3]:
                                    self.vp(f"      · {_m}")
                                # 不追加 stop_reasons，不停
                            else:
                                self.vp(
                                    f"   ⚠️ [fix-73] 产物相似且未深入方向"
                                    f"连续 {self._uncovered_streak} 次未消，"
                                    f"自然安住")
                                stop_reasons.append("产物相似度高，自然安住")
                        else:
                            self._uncovered_streak = 0
                            stop_reasons.append("产物相似度高，自然安住")
                    else:
                        if entry == "both":
                            stable = [s for s in self.pools[entry].duel_suspensions
                                      if s.get("status") == "stable"]
                        else:
                            stable = [s for s in self.pools[entry].suspensions
                                      if s.get("status") == "stable"]
                        if len(stable) >= stable_need:
                            stop_reasons.append("悬置决定稳定，自然安住")''',
        True,
    ),

    # ============================================================
    # 9. [fix-74] all_extra_rounds 2 → 1
    # ============================================================
    (
        "fix-74-all-extra-rounds",
        '''        # v1.21.35 [fix-61] 元层额外多跑 N 圈（用于闭环清算）
        "all_extra_rounds": 2,''',
        '''        # v1.21.35 [fix-61] 元层额外多跑 N 圈（用于闭环清算）
        # v1.21.39 [fix-74] 2 → 1（观察项：元层多跑收益递减）
        "all_extra_rounds": 1,''',
        True,
    ),

    # ============================================================
    # 10. [fix-62 v2] _all_settle_streak < 2 → < 1
    # ============================================================
    (
        "fix-62-v2-strict",
        '''                        if _all_settle_streak < 2:
                            self.vp(f"   ⏸ 元层闭环未清算"
                                    f"（{_cur_uns}/"
                                    f"{_clo_pre['total']} 类张力，"
                                    f"streak={_all_settle_streak}），"
                                    f"推迟停止")
                            stop = ""
                        else:
                            self.vp(f"   ⏹ 元层清算未下降"
                                    f"（连续 {_all_settle_streak} 圈），"
                                    f"不再推迟停止")''',
        '''                        # v1.21.39 [fix-62 v2] streak < 2 → < 1
                        #   只有 unsettled 真正下降那一圈才推迟停止；
                        #   一旦出现不下降，立即不再推迟。
                        if _all_settle_streak < 1:
                            self.vp(f"   ⏸ 元层闭环未清算"
                                    f"（{_cur_uns}/"
                                    f"{_clo_pre['total']} 类张力，"
                                    f"streak={_all_settle_streak}），"
                                    f"推迟停止")
                            stop = ""
                        else:
                            self.vp(f"   ⏹ 元层清算未下降"
                                    f"（连续 {_all_settle_streak} 圈），"
                                    f"不再推迟停止")''',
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
                    help="源文件（v1.21.38）")
    ap.add_argument("--dst", required=True,
                    help="输出文件（v1.21.39）")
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
        print("请检查源文件是否是 v1.21.38。")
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