#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch_v1_21_49.py

把 v1.21.48 升级到 v1.21.49

本次一并修复了以下四类问题（不是零碎 fix，而是一次性梳理）：

  [fix-90] fix-88b 死代码修正（P0）
           a. _prev_missed_n 初始化从 0 改为 None
           b. decreasing 判断加"首次检查视为减少"分支
           c. 日志显示首次检查时用"首次"代替 0
           d. else 分支（无未覆盖方向时）也重置为 None
           理由：v1.21.48 里 _prev_missed_n = 0，
                 _decreasing = (N < 0) 永假，fix-88b 从未触发。

  [fix-91] 参数分层完整化（P1）
           a. 新增 thread_new_similarity / thread_new_overlap（默认 0.70）
              ——线程去重阈值比候选更严，避免换措辞的线头被算作"新"
           b. per_entry 加 structure_saturation_every_n（研究层/元层默认 3）
              ——研究层 2 圈就停是全局参数太紧
           c. run_layer 里加 thread_new_thr / thread_overlap_thr
           d. run_layer 里新增 _is_dup_thread，new_threads 改用它
           理由：局部参数应该能按层配置，而不是全部走全局默认。

  [fix-92] fix-89 diag 日志加开关（P2）
           在 output 段加 show_probe_diag（默认 False）。
           正常情况不打印 diag；异常（缺字段、类型错）仍打印。
           理由：修行层 3 个探针 × 每圈 = 大量噪音。

  [fix-93] _apply_view_to_pool 状态更新逻辑清理（P0）
           把 self-check 反馈（依赖 _sc）和 streak 更新（不依赖 _sc）
           拆成两段。streak 更新独立于 _sc 是否为空。
           理由：v1.21.48 里 streak 更新在 if _sc 块内；
                 self-check 关闭/失败时 streak 不重置，状态污染。

用法:
  python patch_v1_21_49.py --src 元DGTF-V1.21.48.py --dst 元DGTF-V1.21.49.py
  python patch_v1_21_49.py --src 元DGTF-V1.21.48.py --dst 元DGTF-V1.21.49.py --force
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


# ============================================================
# 版本头
# ============================================================
VERSION_OLD = '__version__ = "1.21.48"'
VERSION_NEW = '__version__ = "1.21.49"'

DOC_VERSION_OLD = '元 DGTF · v1.21.48'
DOC_VERSION_NEW = (
    '元 DGTF · v1.21.49\n'
    '\n'
    'v1.21.49 相对 v1.21.48 的改动（v1.21.48 全跑 + 代码梳理）：\n'
    '\n'
    '  [fix-90] fix-88b 死代码修正（P0）：\n'
    '           a. _prev_missed_n 初始化从 0 改为 None\n'
    '           b. decreasing 判断加"首次检查视为减少"分支\n'
    '           c. 日志显示首次检查时用"首次"代替 0\n'
    '           d. else 分支（无未覆盖方向时）也重置为 None\n'
    '           理由：v1.21.48 里 _prev_missed_n = 0，\n'
    '                 _decreasing = (N < 0) 永假，fix-88b 从未触发。\n'
    '\n'
    '  [fix-91] 参数分层完整化（P1）：\n'
    '           a. 新增 thread_new_similarity / thread_new_overlap\n'
    '              ——线程去重阈值比候选更严\n'
    '           b. per_entry 加 structure_saturation_every_n\n'
    '              ——研究层/元层默认 3（原来是全局 2）\n'
    '           c. run_layer 里加 thread_new_thr / thread_overlap_thr\n'
    '           d. run_layer 里新增 _is_dup_thread，new_threads 改用它\n'
    '\n'
    '  [fix-92] fix-89 diag 日志加开关（P2）：\n'
    '           在 output 段加 show_probe_diag（默认 False）。\n'
    '           正常情况不打印 diag；异常仍打印。\n'
    '\n'
    '  [fix-93] _apply_view_to_pool 状态更新逻辑清理（P0）：\n'
    '           把 self-check 反馈（依赖 _sc）和 streak 更新（不依赖 _sc）\n'
    '           拆成两段。streak 更新独立于 _sc 是否为空。\n'
    '           理由：self-check 关闭/失败时 streak 不重置，状态污染。'
)


# ============================================================
# [fix-90a] _prev_missed_n 初始化改为 None
# ============================================================
FIX_90A_OLD = (
    '            # v1.21.48 [fix-88b] 上一圈未深入方向数\n'
    '            #   （用于判断"方向数是否在减少"）\n'
    '            _prev_missed_n = 0'
)

FIX_90A_NEW = (
    '            # v1.21.48 [fix-88b] 上一圈未深入方向数\n'
    '            #   （用于判断"方向数是否在减少"）\n'
    '            # v1.21.49 [fix-90] 改为 None：首次检查视为"减少"\n'
    '            #   否则 0 永远不 decreasing（N < 0 永假），fix-88b 是死代码\n'
    '            _prev_missed_n: Optional[int] = None'
)


# ============================================================
# [fix-90b] decreasing 判断加首次分支
# ============================================================
FIX_90B_OLD = (
    '                        _max_push = int(sp.get(\n'
    '                            "max_uncovered_pushes", 1))\n'
    '                        _decreasing = (_cur_missed_n < _prev_missed_n)'
)

FIX_90B_NEW = (
    '                        _max_push = int(sp.get(\n'
    '                            "max_uncovered_pushes", 1))\n'
    '                        # v1.21.49 [fix-90] 首次检查视为"减少"\n'
    '                        if _prev_missed_n is None:\n'
    '                            _decreasing = True\n'
    '                        else:\n'
    '                            _decreasing = (_cur_missed_n < _prev_missed_n)'
)


# ============================================================
# [fix-90c] 日志显示"首次"
# ============================================================
FIX_90C_OLD = (
    '                            if getattr(self, "verbose", False):\n'
    '                                print(f"   ⚠️ [fix-88b] "\n'
    '                                      f"{_cur_missed_n} 条未深入方向"\n'
    '                                      f"（上次 {_prev_missed_n}，"\n'
    '                                      f"减少中，"\n'
    '                                      f"第 {uncovered_streak}/"\n'
    '                                      f"{_max_push} 次），"\n'
    '                                      f"推迟停止")'
)

FIX_90C_NEW = (
    '                            if getattr(self, "verbose", False):\n'
    '                                _last_disp = (\n'
    '                                    _prev_missed_n\n'
    '                                    if _prev_missed_n is not None\n'
    '                                    else "首次")\n'
    '                                print(f"   ⚠️ [fix-88b] "\n'
    '                                      f"{_cur_missed_n} 条未深入方向"\n'
    '                                      f"（上次 {_last_disp}，"\n'
    '                                      f"减少中，"\n'
    '                                      f"第 {uncovered_streak}/"\n'
    '                                      f"{_max_push} 次），"\n'
    '                                      f"推迟停止")'
)


# ============================================================
# [fix-90d] 放行日志里的方向数显示
# ============================================================
FIX_90D_OLD = (
    '                                if not _decreasing:\n'
    '                                    _why.append(\n'
    '                                        f"方向数未减少"\n'
    '                                        f"（{_prev_missed_n}"\n'
    '                                        f"→{_cur_missed_n}）")'
)

FIX_90D_NEW = (
    '                                if not _decreasing:\n'
    '                                    _prev_disp = (\n'
    '                                        _prev_missed_n\n'
    '                                        if _prev_missed_n is not None\n'
    '                                        else "首次")\n'
    '                                    _why.append(\n'
    '                                        f"方向数未减少"\n'
    '                                        f"（{_prev_disp}"\n'
    '                                        f"→{_cur_missed_n}）")'
)


# ============================================================
# [fix-90e] else 分支重置为 None
# ============================================================
FIX_90E_OLD = (
    '                    else:\n'
    '                        uncovered_streak = 0\n'
    '                        _prev_missed_n = 0'
)

FIX_90E_NEW = (
    '                    else:\n'
    '                        uncovered_streak = 0\n'
    '                        # v1.21.49 [fix-90] 用 None 保持"首次"语义\n'
    '                        _prev_missed_n = None'
)


# ============================================================
# [fix-91a] DEFAULT_CONFIG 加 thread 参数
# ============================================================
FIX_91A_OLD = (
    '        "new_item_similarity": 0.55,\n'
    '        "new_item_overlap": 0.55,'
)

FIX_91A_NEW = (
    '        "new_item_similarity": 0.55,\n'
    '        "new_item_overlap": 0.55,\n'
    '        # v1.21.49 [fix-91] 线程去重阈值（比候选更严）\n'
    '        #   理由：修行层/对撞层换措辞的线头被算作"新"，\n'
    '        #   导致 11 圈不触发"无线头新增"\n'
    '        "thread_new_similarity": 0.70,\n'
    '        "thread_new_overlap": 0.70,'
)


# ============================================================
# [fix-91b] per_entry 加 structure_saturation_every_n
# ============================================================
FIX_91B_OLD = (
    '        "per_entry": {\n'
    '            "0": {"hard_max": 6},\n'
    '            "both": {"soft_max": 5},\n'
    '            "all": {"stable_layers": 2},\n'
    '        },'
)

FIX_91B_NEW = (
    '        "per_entry": {\n'
    '            "0": {"hard_max": 6},\n'
    '            # v1.21.49 [fix-91] 研究层饱和度检查从 2 圈放宽到 3 圈\n'
    '            #   理由：v1.21.48 研究层 2 圈就停，可判定覆盖率仅 33%\n'
    '            "1": {"structure_saturation_every_n": 3},\n'
    '            "both": {"soft_max": 5},\n'
    '            # v1.21.49 [fix-91] 元层同步放宽\n'
    '            "all": {\n'
    '                "stable_layers": 2,\n'
    '                "structure_saturation_every_n": 3,\n'
    '            },\n'
    '        },'
)


# ============================================================
# [fix-91c] run_layer 里加 thread 阈值
# ============================================================
FIX_91C_OLD = (
    '            new_thr = float(sp.get("new_item_similarity", 0.55))\n'
    '            overlap_thr = float(sp.get("new_item_overlap", 0.55))'
)

FIX_91C_NEW = (
    '            new_thr = float(sp.get("new_item_similarity", 0.55))\n'
    '            overlap_thr = float(sp.get("new_item_overlap", 0.55))\n'
    '            # v1.21.49 [fix-91] thread 单独阈值\n'
    '            #   理由：修行层/对撞层"无线头"判据太宽松，\n'
    '            #   换措辞的线头被算作"新"，导致 11 圈不触发\n'
    '            thread_new_thr = float(sp.get("thread_new_similarity", 0.70))\n'
    '            thread_overlap_thr = float(sp.get("thread_new_overlap", 0.70))'
)


# ============================================================
# [fix-91d] _is_dup_thread 定义 + new_threads 改用它
# ============================================================
FIX_91D_OLD = (
    '                # v1.21.26 [fix-23] 双判据：_overlap_coef（主）+ _similar（辅）\n'
    '                def _is_dup(d, x):\n'
    '                    return (_overlap_coef(d, x) >= overlap_thr\n'
    '                            or _similar(d, x, new_thr))\n'
    '\n'
    '                new_amps = [d for d in added_amps\n'
    '                            if not any(_is_dup(d, x) for x in recent_amps)]\n'
    '                new_threads = [d for d in added_threads\n'
    '                               if not any(_is_dup(d, x)\n'
    '                                          for x in recent_threads)]'
)

FIX_91D_NEW = (
    '                # v1.21.26 [fix-23] 双判据：_overlap_coef（主）+ _similar（辅）\n'
    '                def _is_dup(d, x):\n'
    '                    return (_overlap_coef(d, x) >= overlap_thr\n'
    '                            or _similar(d, x, new_thr))\n'
    '\n'
    '                # v1.21.49 [fix-91] thread 用更严的阈值\n'
    '                def _is_dup_thread(d, x):\n'
    '                    return (_overlap_coef(d, x) >= thread_overlap_thr\n'
    '                            or _similar(d, x, thread_new_thr))\n'
    '\n'
    '                new_amps = [d for d in added_amps\n'
    '                            if not any(_is_dup(d, x) for x in recent_amps)]\n'
    '                new_threads = [d for d in added_threads\n'
    '                               if not any(_is_dup_thread(d, x)\n'
    '                                          for x in recent_threads)]'
)


# ============================================================
# [fix-92a] DEFAULT_CONFIG 加 show_probe_diag
# ============================================================
FIX_92A_OLD = (
    '        # 兼容旧字段名（layer_summary 等价于 actions.summarize_views）\n'
    '        "plain_speak": False,\n'
    '        "layer_summary": False,\n'
    '    },'
)

FIX_92A_NEW = (
    '        # 兼容旧字段名（layer_summary 等价于 actions.summarize_views）\n'
    '        "plain_speak": False,\n'
    '        "layer_summary": False,\n'
    '        # v1.21.49 [fix-92] 探针 covers 诊断日志开关\n'
    '        #   False（默认）：只打印异常（字段缺失 / 类型非 list）；\n'
    '        #   True：每次探针都打印 covers_raw → parsed\n'
    '        "show_probe_diag": False,\n'
    '    },'
)


# ============================================================
# [fix-92b] _phase_probe 里的 diag 加开关
# ============================================================
FIX_92B_OLD = (
    '            # v1.21.48 [fix-89] diag 打点\n'
    '            if covers_raw is None:\n'
    '                self.vp("      [fix-89 diag] 探针 covers 字段缺失"\n'
    '                        "（模型未输出）")\n'
    '            elif not isinstance(covers_raw, list):\n'
    '                self.vp(f"      [fix-89 diag] 探针 covers 类型非 list："\n'
    '                        f"{type(covers_raw).__name__}="\n'
    '                        f"{covers_raw!r}")\n'
    '            else:\n'
    '                self.vp(f"      [fix-89 diag] 探针 covers_raw="\n'
    '                        f"{covers_raw} → parsed={covers}")'
)

FIX_92B_NEW = (
    '            # v1.21.48 [fix-89] diag 打点\n'
    '            # v1.21.49 [fix-92] 加开关：正常情况不打印\n'
    '            #   异常永远打印；正常时只在 show_probe_diag=True 时打印\n'
    '            _show_diag = bool(self.config.get("output", {}).get(\n'
    '                "show_probe_diag", False))\n'
    '            if covers_raw is None:\n'
    '                self.vp("      [fix-89 diag] 探针 covers 字段缺失"\n'
    '                        "（模型未输出）")\n'
    '            elif not isinstance(covers_raw, list):\n'
    '                self.vp(f"      [fix-89 diag] 探针 covers 类型非 list："\n'
    '                        f"{type(covers_raw).__name__}="\n'
    '                        f"{covers_raw!r}")\n'
    '            elif _show_diag:\n'
    '                self.vp(f"      [fix-89 diag] 探针 covers_raw="\n'
    '                        f"{covers_raw} → parsed={covers}")'
)


# ============================================================
# [fix-93] _apply_view_to_pool 里 streak 更新逻辑清理
# ============================================================
FIX_93_OLD = (
    '        # v1.21.34 [fix-54] self-check 反馈闭环\n'
    '        _sc = getattr(view, "self_check", None) or {}\n'
    '        if _sc:\n'
    '            _notes = []\n'
    '            if _sc.get("ing_rephrased"):\n'
    '                _notes.append("ing 被判定为复述")\n'
    '            _sc_c = _sc.get("suspicious_candidates") or []\n'
    '            _sc_a = _sc.get("suspicious_amps") or []\n'
    '            if len(_sc_c) >= 3:\n'
    '                _notes.append("可疑候选 " + str(_sc_c))\n'
    '            if len(_sc_a) >= 2:\n'
    '                _notes.append("可疑 & " + str(_sc_a))\n'
    '            if _notes:\n'
    '                _msg = "[上一圈 self-check 反馈] " + "；".join(_notes)\n'
    '                pool.meta.append(_msg)\n'
    '                # v1.21.35 [fix-59] 日志可见化\n'
    '                if getattr(self, "verbose", False):\n'
    '                    print(f"   📝 self-check 反馈写入池：{_msg[:120]}")\n'
    '            # v1.21.36 [fix-64] 反复复述视为 idle\n'
    '            # v1.21.37 [fix-64 修正] 兼容 fix-68 的直接检测\n'
    '            # v1.21.39 [fix-72] 元层 ing 复述直接判 idle（不累积 streak）\n'
    '            # v1.21.43 [fix-75] 放宽：只看 ing_rephrased，不叠加\n'
    '            #   可疑候选数条件。理由：两个条件互相牵制，\n'
    '            #   v1.21.42 里 self-check 说"ing 复述"但可疑候选 < 6，\n'
    '            #   fix-72 一直不触发。\n'
    '            _sc_rephrase = bool(_sc.get("ing_rephrased"))\n'
    '            _direct_rephrase = (getattr(view, "_ing_rephrase_ratio", 0.0)\n'
    '                                >= 0.5)\n'
    '            # v1.21.38 [fix-71] streak 变化可见化（排查累积逻辑）\n'
    '            _rr_ratio = getattr(view, "_ing_rephrase_ratio", None)\n'
    '            _rr_str = (f"{_rr_ratio:.0%}"\n'
    '                       if _rr_ratio is not None else "n/a")\n'
    '            # v1.21.40 [fix-72 v2] 扩展到 both 层\n'
    '            # v1.21.41 [fix-72 v3] 覆盖 self-check 判定的复述\n'
    '            # v1.21.42 [fix-72 v4] 连续 2 圈复述 → 触发停止理由\n'
    '            _is_meta_or_duel = (entry in ("all", "both"))\n'
    '            _rephrase_detected = _direct_rephrase or _sc_rephrase\n'
    '            if _is_meta_or_duel and _rephrase_detected:\n'
    '                # 元层/对撞层 ing 复述是常态；直接判 idle，不累积 streak。\n'
    '                view.idle = True\n'
    '                rephrased_streak = 0\n'
    '                # v1.21.42 [fix-72 v4] 单独累积连续复述\n'
    '                meta_idle_streak += 1\n'
    '                # v1.21.45 [fix-79] 双保险：同步写到 view 属性\n'
    '                try:\n'
    '                    view._meta_idle_streak = meta_idle_streak\n'
    '                except Exception:\n'
    '                    pass\n'
    '                if getattr(self, "verbose", False):\n'
    '                    _layer_label = "元层" if entry == "all" else "对撞层"\n'
    '                    _why = ("direct" if _direct_rephrase\n'
    '                            else "self-check")\n'
    '                    print(f"   ⏸ [fix-72 v3] {_layer_label} ing 复述"\n'
    '                          f"直接判 idle（why={_why}, "\n'
    '                          f"ing_rr={_rr_str}），不累积 streak"\n'
    '                          f"（连续 {meta_idle_streak} 圈）")\n'
    '            elif _is_meta_or_duel:\n'
    '                # v1.21.42 [fix-72 v4] 未复述时重置连续计数\n'
    '                meta_idle_streak = 0\n'
    '                # v1.21.45 [fix-79] 同步重置 view 属性\n'
    '                try:\n'
    '                    view._meta_idle_streak = 0\n'
    '                except Exception:\n'
    '                    pass\n'
    '            else:\n'
    '                if _sc_rephrase or _direct_rephrase:\n'
    '                    rephrased_streak += 1\n'
    '                else:\n'
    '                    rephrased_streak = 0\n'
    '                if getattr(self, "verbose", False):\n'
    '                    print(f"   🔬 rephrase streak={rephrased_streak}"\n'
    '                          f" sc={_sc_rephrase}"\n'
    '                          f" direct={_direct_rephrase}"\n'
    '                          f" ing_rr={_rr_str}"\n'
    '                          f" susp_c={len(_sc_c)}")\n'
    '                if rephrased_streak >= 2:\n'
    '                    view.idle = True\n'
    '                    if getattr(self, "verbose", False):\n'
    '                        # v1.21.43 [fix-75] 打印加上判据来源\n'
    '                        _why_parts = []\n'
    '                        if _sc_rephrase:\n'
    '                            _why_parts.append("self-check")\n'
    '                        if _direct_rephrase:\n'
    '                            _why_parts.append("direct")\n'
    '                        _why_str = "+".join(_why_parts) or "?"\n'
    '                        print(f"   ⏸ self-check 反复复述"\n'
    '                              f"（连续 {rephrased_streak} 圈，"\n'
    '                              f"why={_why_str}），"\n'
    '                              f"标记为空转")'
)

FIX_93_NEW = (
    '        # v1.21.34 [fix-54] self-check 反馈闭环\n'
    '        # v1.21.49 [fix-93] 拆成两段：\n'
    '        #   第 1 段：self-check 反馈写入池（依赖 _sc 有内容）\n'
    '        #   第 2 段：streak 更新（不依赖 _sc 是否有内容）\n'
    '        #   理由：v1.21.48 里 streak 更新在 if _sc 块内；\n'
    '        #   self-check 关闭/失败时 streak 不重置，状态污染。\n'
    '        _sc = getattr(view, "self_check", None) or {}\n'
    '        _sc_c = _sc.get("suspicious_candidates") or []\n'
    '        _sc_a = _sc.get("suspicious_amps") or []\n'
    '\n'
    '        # ---- 第 1 段：self-check 反馈写入池 ----\n'
    '        if _sc:\n'
    '            _notes = []\n'
    '            if _sc.get("ing_rephrased"):\n'
    '                _notes.append("ing 被判定为复述")\n'
    '            if len(_sc_c) >= 3:\n'
    '                _notes.append("可疑候选 " + str(_sc_c))\n'
    '            if len(_sc_a) >= 2:\n'
    '                _notes.append("可疑 & " + str(_sc_a))\n'
    '            if _notes:\n'
    '                _msg = "[上一圈 self-check 反馈] " + "；".join(_notes)\n'
    '                pool.meta.append(_msg)\n'
    '                if getattr(self, "verbose", False):\n'
    '                    print(f"   📝 self-check 反馈写入池：{_msg[:120]}")\n'
    '\n'
    '        # ---- 第 2 段：streak 更新（不依赖 _sc 是否有内容）----\n'
    '        _sc_rephrase = (bool(_sc.get("ing_rephrased")) if _sc else False)\n'
    '        _direct_rephrase = (getattr(view, "_ing_rephrase_ratio", 0.0)\n'
    '                            >= 0.5)\n'
    '        _rr_ratio = getattr(view, "_ing_rephrase_ratio", None)\n'
    '        _rr_str = (f"{_rr_ratio:.0%}"\n'
    '                   if _rr_ratio is not None else "n/a")\n'
    '        _is_meta_or_duel = (entry in ("all", "both"))\n'
    '        _rephrase_detected = _direct_rephrase or _sc_rephrase\n'
    '\n'
    '        if _is_meta_or_duel and _rephrase_detected:\n'
    '            view.idle = True\n'
    '            rephrased_streak = 0\n'
    '            meta_idle_streak += 1\n'
    '            try:\n'
    '                view._meta_idle_streak = meta_idle_streak\n'
    '            except Exception:\n'
    '                pass\n'
    '            if getattr(self, "verbose", False):\n'
    '                _layer_label = "元层" if entry == "all" else "对撞层"\n'
    '                _why = ("direct" if _direct_rephrase\n'
    '                        else "self-check")\n'
    '                print(f"   ⏸ [fix-72 v3] {_layer_label} ing 复述"\n'
    '                      f"直接判 idle（why={_why}, "\n'
    '                      f"ing_rr={_rr_str}），不累积 streak"\n'
    '                      f"（连续 {meta_idle_streak} 圈）")\n'
    '        elif _is_meta_or_duel:\n'
    '            meta_idle_streak = 0\n'
    '            try:\n'
    '                view._meta_idle_streak = 0\n'
    '            except Exception:\n'
    '                pass\n'
    '        else:\n'
    '            if _sc_rephrase or _direct_rephrase:\n'
    '                rephrased_streak += 1\n'
    '            else:\n'
    '                rephrased_streak = 0\n'
    '            if getattr(self, "verbose", False):\n'
    '                print(f"   🔬 rephrase streak={rephrased_streak}"\n'
    '                      f" sc={_sc_rephrase}"\n'
    '                      f" direct={_direct_rephrase}"\n'
    '                      f" ing_rr={_rr_str}"\n'
    '                      f" susp_c={len(_sc_c)}")\n'
    '            if rephrased_streak >= 2:\n'
    '                view.idle = True\n'
    '                if getattr(self, "verbose", False):\n'
    '                    _why_parts = []\n'
    '                    if _sc_rephrase:\n'
    '                        _why_parts.append("self-check")\n'
    '                    if _direct_rephrase:\n'
    '                        _why_parts.append("direct")\n'
    '                    _why_str = "+".join(_why_parts) or "?"\n'
    '                    print(f"   ⏸ self-check 反复复述"\n'
    '                          f"（连续 {rephrased_streak} 圈，"\n'
    '                          f"why={_why_str}），"\n'
    '                          f"标记为空转")'
)


# ============================================================
# 应用逻辑
# ============================================================
def apply_patch(src_text: str, label: str,
                old: str, new: str,
                force: bool) -> tuple[str, bool, str]:
    cnt = src_text.count(old)
    if cnt == 0:
        return src_text, False, f"[X] {label}: 锚点未找到（0 次匹配）"
    if cnt > 1 and not force:
        return (src_text, False,
                f"[X] {label}: 锚点出现 {cnt} 次（歧义）；"
                f"需 --force 或手工修")
    new_text = src_text.replace(old, new, 1)
    return new_text, True, f"[OK] {label}: 已应用（1/{cnt}）"


def main():
    ap = argparse.ArgumentParser(description="v1.21.48 → v1.21.49 patch")
    ap.add_argument("--src", required=True, help="源文件（v1.21.48）")
    ap.add_argument("--dst", required=True, help="目标文件（v1.21.49）")
    ap.add_argument("--force", action="store_true",
                    help="锚点多次出现时也替换第一处")
    args = ap.parse_args()

    src = Path(args.src)
    dst = Path(args.dst)
    if not src.exists():
        print(f"[X] 源文件不存在：{src}")
        sys.exit(1)

    text = src.read_text(encoding="utf-8")
    original_len = len(text)
    print(f"[读入] {src}（{original_len} 字节）")

    # ---- 版本头 ----
    text, ok, msg = apply_patch(text, "版本号", VERSION_OLD, VERSION_NEW,
                                 args.force)
    print(f"  {msg}")
    if not ok:
        print("[X] 版本号替换失败，终止（确认源文件是 v1.21.48）")
        sys.exit(1)

    text, ok, msg = apply_patch(text, "doc-头版本号", DOC_VERSION_OLD,
                                 DOC_VERSION_NEW, args.force)
    print(f"  {msg}")

    # ---- 所有 fix 段 ----
    fixes = [
        ("fix-90a _prev_missed_n = None",
         FIX_90A_OLD, FIX_90A_NEW),
        ("fix-90b decreasing 首次视为减少",
         FIX_90B_OLD, FIX_90B_NEW),
        ("fix-90c 日志显示首次",
         FIX_90C_OLD, FIX_90C_NEW),
        ("fix-90d 放行日志方向数显示",
         FIX_90D_OLD, FIX_90D_NEW),
        ("fix-90e else 分支重置为 None",
         FIX_90E_OLD, FIX_90E_NEW),
        ("fix-91a DEFAULT_CONFIG 加 thread 参数",
         FIX_91A_OLD, FIX_91A_NEW),
        ("fix-91b per_entry 加 structure_saturation_every_n",
         FIX_91B_OLD, FIX_91B_NEW),
        ("fix-91c run_layer 加 thread 阈值",
         FIX_91C_OLD, FIX_91C_NEW),
        ("fix-91d _is_dup_thread 定义 + new_threads 改用它",
         FIX_91D_OLD, FIX_91D_NEW),
        ("fix-92a DEFAULT_CONFIG 加 show_probe_diag",
         FIX_92A_OLD, FIX_92A_NEW),
        ("fix-92b _phase_probe 里 diag 加开关",
         FIX_92B_OLD, FIX_92B_NEW),
        ("fix-93 _apply_view_to_pool 状态更新重构",
         FIX_93_OLD, FIX_93_NEW),
    ]
    all_ok = True
    for label, old, new in fixes:
        text, ok, msg = apply_patch(text, label, old, new, args.force)
        print(f"  {msg}")
        if not ok:
            all_ok = False

    if not all_ok:
        print("\n[X] 有 fix 未成功应用。请核对锚点，或加 --force。")
        print("    未写入目标文件。")
        sys.exit(1)

    # ---- 语法校验 ----
    try:
        compile(text, str(dst), "exec")
    except SyntaxError as e:
        print(f"\n[X] 语法校验失败：{e}")
        print(f"    line {e.lineno}: {e.text}")
        print("    未写入目标文件，请手工核对。")
        sys.exit(1)
    print("  [OK] 语法校验通过")

    dst.write_text(text, encoding="utf-8")
    print(f"\n[写入] {dst}（{len(text)} 字节，"
          f"变化 {len(text) - original_len:+d}）")
    print("\n下一步：")
    print(f"  python {dst.name} '如何看待父母把孩子当成投资'")


if __name__ == "__main__":
    main()