#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF · v1.21.35 补丁脚本（v1.21.34 全跑暴露问题修复）

- 不覆盖源文件
- 每应用一个补丁立即 compile 校验；坏补丁跳过并报告
- 生成新版本文件 + VERSION-1.21.35.md
"""
from __future__ import annotations
import argparse
from pathlib import Path

DEFAULT_SRC = "元DGTF-V1.21.34.py"
DEFAULT_DST = "元DGTF-V1.21.35.py"
DEFAULT_VERSION_FILE = "VERSION-1.21.35.md"

PATCHES = []


def _add(desc, old, new):
    PATCHES.append((desc, old, new))


# ============================================================
# [1] 版本号
# ============================================================
_add("版本号 1.21.34 -> 1.21.35",
     '__version__ = "1.21.34"',
     '__version__ = "1.21.35"')


# ============================================================
# [2] docstring 头部加 v1.21.35 段
# ============================================================
_ANCHOR_DOC = (
    "元 DGTF · v1.21.34\n\n"
    "v1.21.34 相对 v1.21.33 的改动（v1.21.33 全跑暴露问题修复）："
)
_DOC_NEW = "\n".join([
    "元 DGTF · v1.21.35",
    "",
    "v1.21.35 相对 v1.21.34 的改动（v1.21.34 全跑暴露问题修复）：",
    "",
    "  [fix-56] 元层 amp 阈值单设：entry==all 时 thr=0.75",
    "           （元层几乎全是 & 候选，0.55 会反复误报）",
    "  [fix-57] 元层闭环 closure_reason 加上未交代张力列表",
    "  [fix-58] 修行层不用 idle_new_amp 判据：",
    "           修行层产出是视角展开不是结构累积",
    "  [fix-59] self-check 反馈日志可见化：",
    "           写入 pool.meta 时同时打印到终端",
    "  [fix-60] 修行层 hard_max = 6（per_entry）",
    "  [fix-61] 元层额外多跑 N 圈（all_extra_rounds=2）：",
    "           闭环未清算时元层可突破基础圈数去清算",
    "",
    "v1.21.34 相对 v1.21.33 的改动（v1.21.33 全跑暴露问题修复）：",
])
_add("docstring 头部加 v1.21.35 段", _ANCHOR_DOC, _DOC_NEW)


# ============================================================
# [3] [fix-56] 元层 amp 阈值 0.55 -> 0.75
# ============================================================
_ANCHOR56 = "\n".join([
    '            if self.entry in ("0", "1"):',
    '                thr = 0.75',
    '            elif self.entry == "both":',
    '                thr = 0.65',
    '            else:',
    '                thr = 0.55',
])
_NEW56 = "\n".join([
    '            if self.entry in ("0", "1"):',
    '                thr = 0.75',
    '            elif self.entry == "both":',
    '                thr = 0.65',
    '            else:  # all 层',
    '                thr = 0.75',
])
_add("[fix-56] 元层 amp 阈值 0.55 -> 0.75", _ANCHOR56, _NEW56)


# ============================================================
# [4] [fix-57] 元层闭环 closure_reason 加未交代列表
# ============================================================
_ANCHOR57 = "\n".join([
    '            # 元层闭环清算',
    '            if entry == "all" and view is not None:',
    '                clo = self._settle_meta()',
    '                view.meta_closure = clo',
    '                if clo["clean"]:',
    '                    self.vp(f"   🌀 闭环清算：clean=True"',
    '                            f"（对撞 {clo[\'total\']} 类张力全部有交代）")',
    '                else:',
    '                    view.closure_reason = (',
    '                        f"meta_unsettled（{clo[\'unsettled\']}/{clo[\'total\']} "',
    '                        f"类张力未交代）")',
    '                    self.vp(f"   ⚠️ 闭环清算：{clo[\'unsettled\']}/{clo[\'total\']} "',
    '                            f"类张力未交代（不是停止理由）")',
])
_NEW57 = "\n".join([
    '            # 元层闭环清算',
    '            if entry == "all" and view is not None:',
    '                clo = self._settle_meta()',
    '                view.meta_closure = clo',
    '                if clo["clean"]:',
    '                    self.vp(f"   🌀 闭环清算：clean=True"',
    '                            f"（对撞 {clo[\'total\']} 类张力全部有交代）")',
    '                else:',
    '                    # v1.21.35 [fix-57] closure_reason 加未交代列表',
    '                    _unc = clo.get("uncovered") or []',
    '                    _unc_s = "；".join(str(u)[:40] for u in _unc[:5])',
    '                    view.closure_reason = (',
    '                        f"meta_unsettled（{clo[\'unsettled\']}/{clo[\'total\']} "',
    '                        f"类张力未交代：{_unc_s}）")',
    '                    self.vp(f"   ⚠️ 闭环清算：{clo[\'unsettled\']}/{clo[\'total\']} "',
    '                            f"类张力未交代（不是停止理由）")',
    '                    for _u in _unc[:5]:',
    '                        self.vp(f"      · 未交代：{_u}")',
])
_add("[fix-57] 元层闭环 closure_reason 加列表", _ANCHOR57, _NEW57)


# ============================================================
# [5] [fix-58] 修行层不用 idle_new_amp 判据
# ============================================================
_ANCHOR58 = "\n".join([
    '                stop_reasons: List[str] = []',
    '                if rounds_n > 1 and r_idle_limit > 0:',
    '                    if idle_new_amp >= r_idle_limit:',
    '                        if sat_override:',
    '                            stop_reasons.append(',
    '                                f"结构饱和度判定连续无新维度")',
    '                        else:',
    '                            stop_reasons.append(',
    '                                f"连续 {idle_new_amp} 轮无新 &（沉淀完了）")',
    '                    if idle_new_thread >= r_idle_limit:',
    '                        stop_reasons.append(',
    '                            f"连续 {idle_new_thread} 轮无线头新增（方向走完了）")',
])
_NEW58 = "\n".join([
    '                stop_reasons: List[str] = []',
    '                if _total_rounds > 1 and r_idle_limit > 0:',
    '                    # v1.21.35 [fix-58] 修行层不用 idle_new_amp 判据',
    '                    # （修行层产出是视角展开不是结构累积）',
    '                    if entry != "0" and idle_new_amp >= r_idle_limit:',
    '                        if sat_override:',
    '                            stop_reasons.append(',
    '                                f"结构饱和度判定连续无新维度")',
    '                        else:',
    '                            stop_reasons.append(',
    '                                f"连续 {idle_new_amp} 轮无新 &（沉淀完了）")',
    '                    if idle_new_thread >= r_idle_limit:',
    '                        stop_reasons.append(',
    '                            f"连续 {idle_new_thread} 轮无线头新增（方向走完了）")',
])
_add("[fix-58] 修行层不用 idle_new_amp 判据", _ANCHOR58, _NEW58)


# ============================================================
# [6] [fix-59] self-check 反馈日志可见化
# ============================================================
_ANCHOR59 = "\n".join([
    '            if _notes:',
    '                pool.meta.append(',
    '                    "[上一圈 self-check 反馈] " + "；".join(_notes))',
])
_NEW59 = "\n".join([
    '            if _notes:',
    '                _msg = "[上一圈 self-check 反馈] " + "；".join(_notes)',
    '                pool.meta.append(_msg)',
    '                # v1.21.35 [fix-59] 日志可见化',
    '                if getattr(self, "verbose", False):',
    '                    print(f"   📝 self-check 反馈写入池：{_msg[:120]}")',
])
_add("[fix-59] self-check 反馈日志可见化", _ANCHOR59, _NEW59)


# ============================================================
# [7] [fix-60] 修行层 hard_max = 6（per_entry）
# ============================================================
_ANCHOR60 = "\n".join([
    '        "per_entry": {',
    '            "all": {"stable_layers": 2},',
    '        },',
])
_NEW60 = "\n".join([
    '        "per_entry": {',
    '            "0": {"hard_max": 6},',
    '            "all": {"stable_layers": 2},',
    '        },',
])
_add("[fix-60] 修行层 hard_max = 6", _ANCHOR60, _NEW60)


# ============================================================
# [8] [fix-61a] DEFAULT_CONFIG 加 all_extra_rounds
# ============================================================
_ANCHOR61A = "\n".join([
    '        "convergence_window": 2,',
    '        "re_eval_every_n": 1,',
])
_NEW61A = "\n".join([
    '        "convergence_window": 2,',
    '        # v1.21.35 [fix-61] 元层额外多跑 N 圈（用于闭环清算）',
    '        "all_extra_rounds": 2,',
    '        "re_eval_every_n": 1,',
])
_add("[fix-61a] all_extra_rounds 配置", _ANCHOR61A, _NEW61A)


# ============================================================
# [9] [fix-61b] _extra_rounds / _total_rounds 定义
# ============================================================
_ANCHOR61B = "\n".join([
    '            rounds_n = max(1, int(n_rounds or 0)',
    '                         or int(sp.get("hard_max", 6)))',
])
_NEW61B = "\n".join([
    '            rounds_n = max(1, int(n_rounds or 0)',
    '                         or int(sp.get("hard_max", 6)))',
    '            # v1.21.35 [fix-61] 元层额外多跑 N 圈（用于闭环清算）',
    '            _extra_rounds = 0',
    '            if entry == "all":',
    '                _extra_rounds = int(sp.get("all_extra_rounds", 2))',
    '            _total_rounds = rounds_n + _extra_rounds',
])
_add("[fix-61b] _total_rounds 定义", _ANCHOR61B, _NEW61B)


# ============================================================
# [10] [fix-61c] for 循环范围 + 圈数日志
# ============================================================
_ANCHOR61C = "\n".join([
    '            for r in range(rounds_n):',
    '                layer_no = r + 1',
    '                role = ("摊开" if r == 0 else "收束" if r == 2 else "深入")',
    '                if rounds_n > 1:',
    '                    self.vp(f"\\n   ↻ 第 {layer_no}/{rounds_n} 圈 · {role}"',
    '                            f"{\'（带着上一圈 \' + str(len(seeds)) + \' 个重点）\'',
    '                               if seeds else \'\'}")',
])
_NEW61C = "\n".join([
    '            for r in range(_total_rounds):',
    '                layer_no = r + 1',
    '                role = ("摊开" if r == 0 else "收束" if r == 2 else "深入")',
    '                if _total_rounds > 1:',
    '                    self.vp(f"\\n   ↻ 第 {layer_no}/{_total_rounds} 圈 · {role}"',
    '                            f"{\'（带着上一圈 \' + str(len(seeds)) + \' 个重点）\'',
    '                               if seeds else \'\'}")',
])
_add("[fix-61c] for 循环范围 + 圈数日志", _ANCHOR61C, _NEW61C)


# ============================================================
# [11] [fix-61d] [fix-53] 条件扩展到 _total_rounds
# ============================================================
_ANCHOR61D = "\n".join([
    '                # v1.21.34 [fix-53] 元层闭环清算优先于停止',
    '                if stop and entry == "all" and layer_no < rounds_n:',
])
_NEW61D = "\n".join([
    '                # v1.21.34 [fix-53] 元层闭环清算优先于停止',
    '                # v1.21.35 [fix-61] 扩展到 _total_rounds',
    '                if (stop and entry == "all"',
    '                        and layer_no < _total_rounds):',
])
_add("[fix-61d] [fix-53] 条件扩展到 _total_rounds",
     _ANCHOR61D, _NEW61D)


# ============================================================
# 版本说明
# ============================================================
VERSION_MD_LINES = [
    "# 元 DGTF · v1.21.35 版本更新说明",
    "",
    "**发布日期**：2026-09-27  ",
    "**上一版本**：v1.21.34  ",
    "**类型**：v1.21.34 全跑暴露问题修复",
    "",
    "---",
    "",
    "## 一、背景",
    "",
    "v1.21.34 全跑（四层 4 圈）暴露 4 个问题：",
    "",
    "1. 元层 amp 占比 89%/100%/63%，阈值 0.55 反复误报；",
    "2. 元层闭环 closure_reason 只写数字，无未交代张力列表；",
    "3. 修行层跑满 4 圈未触发任何停止判据，判据不适配修行层；",
    "4. self-check 反馈写进 pool.meta 但终端不可见。",
    "",
    "---",
    "",
    "## 二、改动清单",
    "",
    "### [fix-56] 元层 amp 阈值单设",
    "",
    "entry==all 时 amp 比例阈值 thr 从 0.55 提到 0.75。",
    "",
    "理由：元层几乎全是 & 候选（position 大量 0），",
    "0.55 阈值会把元层正常工作误报为 amp 比例偏高。",
    "",
    "### [fix-57] 元层闭环 closure_reason 加列表",
    "",
    "闭环清算 clean=False 时，closure_reason 除数字外还包含",
    "具体未交代张力列表；终端也逐条打印未交代张力。",
    "",
    "### [fix-58] 修行层不用 idle_new_amp 判据",
    "",
    "修行层禁用 idle_new_amp 停止判据。",
    "",
    "理由：修行层产出是视角展开不是结构累积，",
    "连续无新 & 在修行层意义不同。idle_new_thread 判据保留。",
    "",
    "### [fix-59] self-check 反馈日志可见化",
    "",
    "_apply_view_to_pool 写入 pool.meta 时同步打印到终端。",
    "",
    "### [fix-60] 修行层 hard_max = 6",
    "",
    "DEFAULT_CONFIG 加 per_entry[\"0\"][\"hard_max\"] = 6。",
    "",
    "理由：修行层 4 圈仍持续有新 &，4 圈不足以触发停止判据。",
    "",
    "### [fix-61] 元层额外多跑 N 圈",
    "",
    "新增 all_extra_rounds 配置（默认 2）。",
    "",
    "[fix-53] 元层闭环优先于停止的条件从 layer_no < rounds_n",
    "扩展到 layer_no < _total_rounds。",
    "",
    "效果：元层闭环未清算时，可在基础圈数之外多跑最多 2 圈",
    "去尝试清算。",
    "",
    "---",
    "",
    "## 三、配置变更",
    "",
    "dgtf_config.yaml 的 spiral 段可新增：",
    "",
    "    spiral:",
    "      all_extra_rounds: 2",
    "      per_entry:",
    "        \"0\":",
    "          hard_max: 6",
    "",
    "若不添加，代码取默认值。",
    "",
    "---",
    "",
    "## 四、兼容性",
    "",
    "- 向后兼容：不改变任何函数签名；",
    "- 不改变宪法级原则；",
    "- 不影响单圈行为。",
    "",
    "---",
    "",
    "## 五、建议验证",
    "",
    "    python -m py_compile 元DGTF-V1.21.35.py",
    "    python 元DGTF-V1.21.35.py \"AI是否可以完成数字ic设计\" \\",
    "        --route 0,1,both,all --rounds 0:4,1:4,both:4,all:4",
    "",
    "观察：",
    "1. 元层是否不再触发 too_many_amp_candidates（[fix-56]）；",
    "2. 元层闭环未清算时是否打印具体未交代张力列表（[fix-57]）；",
    "3. 修行层是否不再因 idle_new_amp 触发停止（[fix-58]）；",
    "4. 终端是否出现 [上一圈 self-check 反馈] 日志（[fix-59]）；",
    "5. 元层是否可能跑超过 4 圈（[fix-61]）。",
    "",
]


def build_version_md():
    return "\n".join(VERSION_MD_LINES)


# ============================================================
# 应用（带自检）
# ============================================================
def apply_patches(src_text, verbose=True):
    text = src_text
    applied = []
    failed = []
    for i, (desc, old, new) in enumerate(PATCHES, 1):
        cnt = text.count(old)
        if cnt == 0:
            failed.append((i, desc, "锚点未找到"))
            if verbose:
                print("  [{}] {} -> 跳过（锚点未找到）".format(i, desc))
                print("      期望片段（前 240 字）：")
                print("      " + old[:240].replace("\n", "\n      "))
            continue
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
    print("[OK] 写出：" + str(dst) + "（" + str(len(new_text)) + " 字符）")
    print("[OK] 成功补丁 {}/{}".format(len(applied), len(PATCHES)))

    if failed:
        print("[!] 跳过补丁 " + str(len(failed)) + " 个：")
        for i, desc, why in failed:
            print("     [{}] {} - {}".format(i, desc, why))

    if ok:
        ver.write_text(build_version_md(), encoding="utf-8")
        print("[OK] 版本说明：" + str(ver))
        print("")
        print("下一步：")
        print("   python -m py_compile " + str(dst))
        print("   若通过，运行四层回归：")
        print("   python " + str(dst) + " \"AI是否可以完成数字ic设计\" "
              "--route 0,1,both,all --rounds 0:4,1:4,both:4,all:4")


if __name__ == "__main__":
    main()