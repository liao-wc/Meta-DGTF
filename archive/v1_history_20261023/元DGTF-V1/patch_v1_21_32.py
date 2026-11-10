#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF · v1.21.32 补丁脚本（带自检）
- 每应用一个补丁就 compile() 验证
- 坏补丁自动跳过并报告，其余继续
- 不覆盖源文件
"""
from __future__ import annotations
import argparse
from pathlib import Path

DEFAULT_SRC = "元DGTF-V1.21.31.py"
DEFAULT_DST = "元DGTF-V1.21.32.py"
DEFAULT_VERSION_FILE = "VERSION-1.21.32.md"

PATCHES = []


def _add(desc, old, new):
    PATCHES.append((desc, old, new))


# [1] 版本号
_add("版本号", '__version__ = "1.21.31"', '__version__ = "1.21.32"')


# [2] docstring 头部
_ANCHOR_DOC = "元 DGTF · v1.21.31\n\nv1.21.31 相对 v1.21.30 的改动（鲁棒性修复）："
_DOC_NEW = "\n".join([
    "元 DGTF · v1.21.32",
    "",
    "v1.21.32 相对 v1.21.31 的改动：",
    "",
    "  [fix-37] 跨圈合并后重跑质量闭环",
    "  [fix-38] all 层候选漂移检测",
    "  [fix-39] all 层 prompt 硬约束",
    "  [fix-40] 研究层正文债务同步",
    "  [fix-41] 结构饱和度停止理由透明化",
    "  [fix-42] 双通道收敛加窗口",
    "  [fix-43] 新增 _cross_round_dedup()",
    "",
    "v1.21.31 相对 v1.21.30 的改动（鲁棒性修复）：",
])
_add("docstring", _ANCHOR_DOC, _DOC_NEW)


# [3] 插入 helper（模块级）
_ANCHOR_OVERLAP = 'def _overlap_coef(a: str, b: str, top_n: int = 8) -> float:'
_HELPERS = "\n".join([
    "def _cross_round_dedup(items, overlap_thr=0.65,",
    "                       sim_thr=0.75, max_n=None):",
    "    if not items:",
    "        return []",
    "    kept = []",
    "    for it in items:",
    '        d = str(it.get("desc", "")).strip()',
    "        if not d:",
    "            continue",
    "        dup = False",
    "        for k in kept:",
    '            kd = str(k.get("desc", "")).strip()',
    "            if not kd:",
    "                continue",
    "            if (_overlap_coef(d, kd) >= overlap_thr",
    "                    or _similar(d, kd, sim_thr)):",
    "                dup = True",
    "                break",
    "        if not dup:",
    "            kept.append(it)",
    "    if max_n is not None and len(kept) > max_n:",
    "        kept = kept[:max_n]",
    "    return kept",
    "",
    "",
    "def _all_candidate_drift_rate(candidates):",
    "    if not candidates:",
    "        return 0.0",
    "    markers = (",
    '        "view0", "view1", "view both",',
    '        "两个 view", "两边", "两侧", "上游",',
    '        "对撞层", "研究层", "修行层",',
    '        "多个 view", "三个 view", "四个 view",',
    "    )",
    "    n = 0",
    "    for c in candidates:",
    '        d = str(c.get("desc", ""))',
    "        if any(m in d for m in markers):",
    "            n += 1",
    "    return n / len(candidates)",
    "",
    "",
    _ANCHOR_OVERLAP,
])
_add("插入 helper", _ANCHOR_OVERLAP, _HELPERS)


# [4] all_yang 硬约束
_ANCHOR_YANG = (
    '落在哪里是确定的\\n"\n'
    '            "候选的对象是 all 这个状态本身，不是任何一个 view 的内容。\\n"'
)
_YANG_NEW = "\n".join([
    _ANCHOR_YANG,
    '            "\\n"',
    '            "【★ v1.21.32 硬约束】\\n"',
    '            "如果一条候选以 view0 / view1 / both / 两边 / 上游 / "',
    '            "对撞层 / 研究层 / 修行层 为主语或宾语，\\n"',
    '            "它不是 all 的候选——这种候选应被丢弃，不要写。\\n"',
    '            "all 的候选必须回答：作为整体，all 自身是什么。\\n"',
])
_add("all_yang 硬约束", _ANCHOR_YANG, _YANG_NEW)


# [5] all_yin 硬约束
_ANCHOR_YIN = (
    '没被整体收进去\\n"\n'
    '            "候选的对象是 all 这个状态本身，不是任何一个 view 的内容。\\n"'
)
_YIN_NEW = "\n".join([
    _ANCHOR_YIN,
    '            "\\n"',
    '            "【★ v1.21.32 硬约束】\\n"',
    '            "如果一条候选以 view0 / view1 / both / 两边 / 上游 / "',
    '            "对撞层 / 研究层 / 修行层 为主语或宾语，\\n"',
    '            "它不是 all 的候选——这种候选应被丢弃，不要写。\\n"',
    '            "all 的候选必须回答：作为整体，all 自身是什么。\\n"',
])
_add("all_yin 硬约束", _ANCHOR_YIN, _YIN_NEW)


# [6] convergence_window
_ANCHOR_CFG = (
    '        "stall_streak_limit": 2,\n'
    '        "min_distance_improvement": 0.03,\n'
)
_CFG_NEW = "\n".join([
    '        "stall_streak_limit": 2,',
    '        "min_distance_improvement": 0.03,',
    '        "convergence_window": 2,',
    "",
])
_add("convergence_window", _ANCHOR_CFG, _CFG_NEW)


# [7] 债务同步留痕
_ANCHOR_DEBT = (
    '            if sid not in sub_by_id:\n'
    '                continue\n'
    '            view.deferrals.append({\n'
    '                "sub_id": sid,\n'
    '                "reason": str(d.get("reason", "")).strip()[:200],\n'
    '                "revisit_condition": str(d.get("revisit_condition", "")).strip()[:120]})'
)
_DEBT_NEW = "\n".join([
    '            if sid not in sub_by_id:',
    "                _r = str(d.get('reason', ''))[:60]",
    "                _rc = str(d.get('revisit_condition', ''))[:60]",
    "                view.errors.append(",
    "                    'unsynced_deferral sub_id=' + str(sid)",
    "                    + ' reason=' + _r + ' revisit=' + _rc)",
    "                continue",
    "            view.deferrals.append({",
    '                "sub_id": sid,',
    '                "reason": str(d.get("reason", "")).strip()[:200],',
    '                "revisit_condition": str(d.get("revisit_condition", "")).strip()[:120]})',
])
_add("债务同步", _ANCHOR_DEBT, _DEBT_NEW)


# [8] sat_override 初始化
_ANCHOR_SAT_INIT = (
    '                idle_new_amp = 0 if new_amps else idle_new_amp + 1\n'
    '                idle_new_thread = 0 if new_threads else idle_new_thread + 1\n'
    '                idle_stall = idle_stall + 1 if stalled else 0\n'
)
_SAT_INIT_NEW = (
    _ANCHOR_SAT_INIT
    + '                sat_override = False\n'
)
_add("sat_override init", _ANCHOR_SAT_INIT, _SAT_INIT_NEW)


# [9] 置 sat_override
_ANCHOR_SAT_SET = (
    '                    if sat_verdict is False:\n'
    '                        idle_new_amp = max(idle_new_amp, r_idle_limit)\n'
)
_SAT_SET_NEW = "\n".join([
    '                    if sat_verdict is False:',
    '                        idle_new_amp = max(idle_new_amp, r_idle_limit)',
    '                        sat_override = True',
])
_add("置 sat_override", _ANCHOR_SAT_SET, _SAT_SET_NEW)


# [10] 停止理由透明化
_ANCHOR_STOP = (
    '                if rounds_n > 1 and r_idle_limit > 0:\n'
    '                    if idle_new_amp >= r_idle_limit:\n'
    '                        stop_reasons.append(\n'
    '                            f"连续 {idle_new_amp} 轮无新 &（沉淀完了）")\n'
)
_STOP_NEW = "\n".join([
    '                if rounds_n > 1 and r_idle_limit > 0:',
    '                    if idle_new_amp >= r_idle_limit:',
    '                        if sat_override:',
    '                            stop_reasons.append(',
    '                                f"结构饱和度判定连续无新维度")',
    '                        else:',
    '                            stop_reasons.append(',
    '                                f"连续 {idle_new_amp} 轮无新 &（沉淀完了）")',
])
_add("停止理由", _ANCHOR_STOP, _STOP_NEW)


# [11] dec 收敛窗口
_ANCHOR_DEC = (
    '        if self.dec_tracker is None or self.und_tracker is None:\n'
    '            return\n'
    '        # 可判定通道：用 max(cov_before, cov) 判收敛\n'
    '        if cov_before is not None:\n'
    '            answered = sum(\n'
    '                1 for s in self.pools["1"].sub_questions\n'
    '                if s.get("decidability") == "decidable"\n'
    '                and s.get("status") == "answered")\n'
    '            effective_cov = max(\n'
    '                cov_before,\n'
    '                cov if cov is not None else 0.0)\n'
    '            self.dec_tracker.update_decidable(effective_cov, answered)\n'
    '            if (effective_cov >= 0.7\n'
    '                    and not self.dec_tracker.converged):\n'
    '                self.dec_tracker.mark_converged(layer_no)\n'
    '                self.vp(f"   📗 可判定通道收敛"\n'
    '                        f"（第 {layer_no} 圈，cov={effective_cov:.0%}）")'
)
_DEC_NEW = "\n".join([
    '        if self.dec_tracker is None or self.und_tracker is None:',
    '            return',
    '        if not hasattr(self, "_dec_conv_streak"):',
    '            self._dec_conv_streak = 0',
    '        if not hasattr(self, "_und_conv_streak"):',
    '            self._und_conv_streak = 0',
    '        conv_window = int(self.config.get("spiral", {}).get(',
    '            "convergence_window", 2))',
    '        if cov_before is not None:',
    '            answered = sum(',
    '                1 for s in self.pools["1"].sub_questions',
    '                if s.get("decidability") == "decidable"',
    '                and s.get("status") == "answered")',
    '            effective_cov = max(',
    '                cov_before,',
    '                cov if cov is not None else 0.0)',
    '            self.dec_tracker.update_decidable(effective_cov, answered)',
    '            if effective_cov >= 0.7:',
    '                self._dec_conv_streak += 1',
    '            else:',
    '                self._dec_conv_streak = 0',
    '            if (self._dec_conv_streak >= conv_window',
    '                    and not self.dec_tracker.converged):',
    '                self.dec_tracker.mark_converged(layer_no)',
    '                self.vp(f"   📗 可判定通道收敛"',
    '                        f"（第 {layer_no} 圈，cov={effective_cov:.0%}）")',
])
_add("dec 收敛", _ANCHOR_DEC, _DEC_NEW)


# [12] und 收敛窗口
_ANCHOR_UND = (
    '        if (len(und_amps) >= 2 and und_clarity >= 0.6\n'
    '                and not self.und_tracker.converged):\n'
    '            self.und_tracker.mark_converged(layer_no)\n'
    '            self.vp(f"   📘 不可判定通道收敛（第 {layer_no} 圈）")'
)
_UND_NEW = "\n".join([
    '        if len(und_amps) >= 2 and und_clarity >= 0.6:',
    '            self._und_conv_streak += 1',
    '        else:',
    '            self._und_conv_streak = 0',
    '        if (self._und_conv_streak >= conv_window',
    '                and not self.und_tracker.converged):',
    '            self.und_tracker.mark_converged(layer_no)',
    '            self.vp(f"   📘 不可判定通道收敛（第 {layer_no} 圈）")',
])
_add("und 收敛", _ANCHOR_UND, _UND_NEW)


# [13] 合并后重跑质量闭环（关键修复）
_ANCHOR_MERGE = (
    '                actual_rounds = view.rounds_run or rounds_n\n'
    '                self.vp(f"   🧺 跨圈合并：候选 {len(all_candidates)} 条 / "\n'
    '                        f"& {len(all_amps)} 条 / 线头 {len(all_threads)} 条"\n'
    '                        f"（去重后，覆盖 {actual_rounds} 圈）")'
)
_MERGE_NEW = "\n".join([
    '                actual_rounds = view.rounds_run or rounds_n',
    '                self.vp(f"   🧺 跨圈合并：候选 {len(all_candidates)} 条 / "',
    '                        f"& {len(all_amps)} 条 / 线头 {len(all_threads)} 条"',
    '                        f"（去重后，覆盖 {actual_rounds} 圈）")',
    '',
    '                # v1.21.32 [fix-37] 合并后二次去重',
    '                _cb = len(view.candidates or [])',
    '                _ab = len(view.amps or [])',
    '                _tb = len(view.threads or [])',
    '                view.candidates = _cross_round_dedup(',
    '                    view.candidates or [],',
    '                    overlap_thr=0.65, sim_thr=0.75, max_n=80)',
    '                view.amps = _cross_round_dedup(',
    '                    view.amps or [],',
    '                    overlap_thr=0.65, sim_thr=0.75, max_n=30)',
    '                view.threads = _cross_round_dedup(',
    '                    view.threads or [],',
    '                    overlap_thr=0.65, sim_thr=0.75, max_n=20)',
    '                if (_cb != len(view.candidates)',
    '                        or _ab != len(view.amps)',
    '                        or _tb != len(view.threads)):',
    '                    self.vp(',
    '                        f"   🧹 合并后二次去重："',
    '                        f"候选 {_cb}->{len(view.candidates)} / "',
    '                        f"& {_ab}->{len(view.amps)} / "',
    '                        f"线头 {_tb}->{len(view.threads)}")',
    '',
    '                # v1.21.32 [fix-37] 重跑质量检查',
    '                _dg = DGTF(entry, self.llm, self.config)',
    '                _dg.verbose = False',
    '                view.quality_flags = _dg._quality_check(',
    '                    view, self.pools[entry], actual_rounds)',
    '                view.quality_verdict = _dg._quality_verdict(',
    '                    view.quality_flags)',
    '',
    '                # v1.21.32 [fix-38] all 层候选漂移检测',
    '                if entry == "all":',
    '                    _drift = _all_candidate_drift_rate(view.candidates)',
    '                    if _drift > 0.5:',
    '                        view.quality_flags.append(',
    '                            f"all_candidate_drift({_drift:.0%})")',
    '                        view.quality_verdict = (',
    '                            f"all 层候选漂移：{_drift:.0%}")',
    '',
    '                if view.quality_flags:',
    '                    self.vp("   ⚑ 合并后质量线索："',
    '                            + ", ".join(view.quality_flags))',
])
_add("合并后质量闭环", _ANCHOR_MERGE, _MERGE_NEW)


# ============================================================
# 版本说明
# ============================================================
VERSION_MD = "\n".join([
    "# 元 DGTF · v1.21.32 版本更新说明",
    "",
    "**发布日期**：2026-09-27",
    "**上一版本**：v1.21.31",
    "**类型**：跨圈质量闭环 + 去重增强",
    "",
    "## 改动清单",
    "",
    "- [fix-37] 跨圈合并后重跑质量闭环",
    "- [fix-38] all 层候选漂移检测",
    "- [fix-39] all 层 prompt 硬约束",
    "- [fix-40] 研究层正文债务同步",
    "- [fix-41] 结构饱和度停止理由透明化",
    "- [fix-42] 双通道收敛加窗口",
    "- [fix-43] 新增 _cross_round_dedup()",
    "",
    "## 配置变更",
    "",
    "dgtf_config.yaml 的 spiral 段新增：",
    "",
    "    convergence_window: 2",
    "",
    "## 兼容性",
    "",
    "不改变宪法级原则；不影响单圈行为。",
    "",
    "## 建议验证",
    "",
    "    python -m py_compile 元DGTF-V1.21.32.py",
    "    python 元DGTF-V1.21.32.py \"AI是否可以完成数字ic设计\" --route 0,1 --rounds 0:4,1:4 --quiet",
    "",
])


# ============================================================
# 应用（带自检）
# ============================================================
def apply_patches(src_text, verbose=True):
    text = src_text
    applied = []
    failed = []
    for i, (desc, old, new) in enumerate(PATCHES, 1):
        if old not in text:
            failed.append((i, desc, "锚点未找到"))
            if verbose:
                print("  [{}] {} -> 跳过（锚点未找到）".format(i, desc))
            continue
        cnt = text.count(old)
        if cnt > 1:
            failed.append((i, desc, "锚点不唯一 x{}".format(cnt)))
            if verbose:
                print("  [{}] {} -> 跳过（锚点 x{}）".format(i, desc, cnt))
            continue
        candidate = text.replace(old, new, 1)
        try:
            compile(candidate, "<patched>", "exec")
        except SyntaxError as e:
            failed.append((i, desc,
                           "语法错误 line {}: {}".format(e.lineno, e.msg)))
            if verbose:
                print("  [{}] {} -> 跳过（语法错误 line {}）".format(
                    i, desc, e.lineno))
                # 打印出错行上下文
                lines = candidate.splitlines()
                lo = max(0, (e.lineno or 1) - 3)
                hi = min(len(lines), (e.lineno or 1) + 2)
                for j in range(lo, hi):
                    marker = ">>>" if j == (e.lineno or 1) - 1 else "   "
                    print("      {} {:5d}| {}".format(
                        marker, j + 1, lines[j]))
            continue
        text = candidate
        applied.append((i, desc))
        if verbose:
            print("  [{}] {} -> OK".format(i, desc))
    return text, applied, failed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=DEFAULT_SRC)
    ap.add_argument("--dst", default=DEFAULT_DST)
    ap.add_argument("--version-file", default=DEFAULT_VERSION_FILE)
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    src = Path(args.src)
    dst = Path(args.dst)
    ver = Path(args.version_file)

    if not src.exists():
        print("[X] 源文件不存在：" + str(src))
        raise SystemExit(1)
    if dst.exists() and not args.force:
        print("[X] 输出已存在：" + str(dst) + "（加 --force 或改 --dst）")
        raise SystemExit(1)

    src_text = src.read_text(encoding="utf-8")
    print("读取：" + str(src) + "（" + str(len(src_text)) + " 字符）")
    print("应用补丁：")

    new_text, applied, failed = apply_patches(src_text, verbose=True)

    # 最终编译校验
    try:
        compile(new_text, str(dst), "exec")
        ok = True
    except SyntaxError as e:
        ok = False
        print("")
        print("[X] 最终文件语法错误：line {}: {}".format(e.lineno, e.msg))
        lines = new_text.splitlines()
        lo = max(0, (e.lineno or 1) - 3)
        hi = min(len(lines), (e.lineno or 1) + 2)
        for j in range(lo, hi):
            marker = ">>>" if j == (e.lineno or 1) - 1 else "   "
            print("   {} {:5d}| {}".format(marker, j + 1, lines[j]))

    dst.write_text(new_text, encoding="utf-8")
    print("")
    print("[OK] 写出：" + str(dst))
    print("[OK] 成功补丁 " + str(len(applied)) + "/" + str(len(PATCHES)))

    if failed:
        print("[!] 跳过补丁 " + str(len(failed)) + " 个：")
        for i, desc, why in failed:
            print("     [{}] {} - {}".format(i, desc, why))

    if ok:
        ver.write_text(VERSION_MD, encoding="utf-8")
        print("[OK] 版本说明：" + str(ver))
        print("")
        print("下一步：")
        print("   python -m py_compile " + str(dst))
        print("   若通过，即可运行。")


if __name__ == "__main__":
    main()