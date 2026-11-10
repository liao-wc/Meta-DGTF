#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF · v1.21.34 补丁脚本（v1.21.33 全跑暴露问题修复）

- 不覆盖源文件
- 每应用一个补丁立即 compile 校验；坏补丁跳过并报告
- 生成新版本文件 + VERSION-1.21.34.md
"""
from __future__ import annotations
import argparse
from pathlib import Path

DEFAULT_SRC = "元DGTF-V1.21.33.py"
DEFAULT_DST = "元DGTF-V1.21.34.py"
DEFAULT_VERSION_FILE = "VERSION-1.21.34.md"

PATCHES = []


def _add(desc, old, new):
    PATCHES.append((desc, old, new))


# ============================================================
# [1] 版本号
# ============================================================
_add("版本号 1.21.33 -> 1.21.34",
     '__version__ = "1.21.33"',
     '__version__ = "1.21.34"')


# ============================================================
# [2] docstring 头部加 v1.21.34 段
# ============================================================
_ANCHOR_DOC = (
    "元 DGTF · v1.21.33\n\n"
    "v1.21.33 相对 v1.21.32 的改动（v1.21.32 全跑暴露问题修复）："
)
_DOC_NEW = "\n".join([
    "元 DGTF · v1.21.34",
    "",
    "v1.21.34 相对 v1.21.33 的改动（v1.21.33 全跑暴露问题修复）：",
    "",
    "  [fix-50] 回退 [fix-46]：all 层候选漂移 markers 撤掉 all 前缀",
    "           （all 的 / all 中 / all 里 / all 自身 / all 作为）——",
    "           它们是误报源；元层描述 all 自身应被允许。",
    "  [fix-51] [fix-45] 降级：元层饱和度不直接推 idle_new_amp，",
    "           只作日志与软信号；避免元层单靠饱和度提前停。",
    "  [fix-52] both 层 amp 阈值单设：",
    "           entry==both 时 thr=0.65（不是 0.55）。",
    "  [fix-53] 元层闭环清算优先于停止：",
    "           元层若还有对撞张力未交代，推迟停止。",
    "  [fix-54] self-check 反馈闭环：",
    "           ing_rephrased=True 或 suspicious 超阈值时，",
    "           写回 pool.meta，下一圈 prompt 能读到。",
    "  [fix-55] 体力耗尽标记明确化：",
    "           stop_reason 里写明「未触发任何停止判据，是被截断」",
    "           避免与自然停止混淆。",
    "",
    "v1.21.33 相对 v1.21.32 的改动（v1.21.32 全跑暴露问题修复）：",
])
_add("docstring 头部加 v1.21.34 段", _ANCHOR_DOC, _DOC_NEW)


# ============================================================
# [3] [fix-50] 回退 markers 扩展
# ============================================================
_ANCHOR_MARKERS = (
    '        "多个 view", "三个 view", "四个 view",\n'
    '        "all 的", "all 中", "all 里", "all 自身", "all 作为",\n'
    '    )'
)
_MARKERS_NEW = (
    '        "多个 view", "三个 view", "四个 view",\n'
    '    )'
)
_add("[fix-50] 回退 markers", _ANCHOR_MARKERS, _MARKERS_NEW)


# ============================================================
# [4] [fix-52] both 层 amp 阈值单设
# ============================================================
_ANCHOR_AMP_THR = (
    '            thr = 0.75 if self.entry in ("0", "1") else 0.55'
)
_AMP_THR_NEW = "\n".join([
    '            if self.entry in ("0", "1"):',
    '                thr = 0.75',
    '            elif self.entry == "both":',
    '                thr = 0.65',
    '            else:',
    '                thr = 0.55',
])
_add("[fix-52] both 层 amp 阈值 0.65", _ANCHOR_AMP_THR, _AMP_THR_NEW)


# ============================================================
# [5] [fix-51] 元层饱和度不直接推 idle_new_amp
# ============================================================
_ANCHOR_SAT_SET = (
    '                    if sat_verdict is False:\n'
    '                        idle_new_amp = max(idle_new_amp, r_idle_limit)\n'
    '                        sat_override = True\n'
    '                        self.vp(f"      ↳ 无新维度，idle_new_amp 推到 "\n'
    '                                f"{idle_new_amp}（视为无新 &）")\n'
    '                    elif sat_verdict is True:\n'
    '                        idle_new_amp = 0\n'
    '                        self.vp(f"      ↳ 有新维度，idle_new_amp 重置为 0")'
)
_SAT_SET_NEW = "\n".join([
    '                    if sat_verdict is False:',
    '                        if entry == "1":',
    '                            idle_new_amp = max(idle_new_amp, r_idle_limit)',
    '                            sat_override = True',
    '                            self.vp(f"      ↳ 无新维度，idle_new_amp 推到 "',
    '                                    f"{idle_new_amp}（视为无新 &）")',
    '                        else:',
    '                            self.vp(f"      ↳ 元层无新维度（软判据，"',
    '                                    f"不直接推 idle_new_amp）")',
    '                    elif sat_verdict is True:',
    '                        idle_new_amp = 0',
    '                        self.vp(f"      ↳ 有新维度，idle_new_amp 重置为 0")',
])
_add("[fix-51] 元层饱和度软判据", _ANCHOR_SAT_SET, _SAT_SET_NEW)


# ============================================================
# [6] [fix-53] 元层闭环优先于停止
# ============================================================
_ANCHOR_MINR = (
    '                # min_rounds 拦截早停\n'
    '                min_r = int((sp.get("min_rounds") or {}).get(entry, 0))\n'
    '                if stop and layer_no < min_r:\n'
    '                    self.vp(f"   ⏸ 停止理由「{stop}」被 min_rounds={min_r} "\n'
    '                            f"拦截，继续第 {layer_no + 1} 圈")\n'
    '                    stop = ""\n'
    '                if stop:\n'
    '                    view.stop_reason = stop\n'
    '                    self.vp(f"   ⏹ 螺旋停止（第 {layer_no} 圈）：{stop}")\n'
    '                    break'
)
_MINR_NEW = "\n".join([
    '                # min_rounds 拦截早停',
    '                min_r = int((sp.get("min_rounds") or {}).get(entry, 0))',
    '                if stop and layer_no < min_r:',
    '                    self.vp(f"   ⏸ 停止理由「{stop}」被 min_rounds={min_r} "',
    '                            f"拦截，继续第 {layer_no + 1} 圈")',
    '                    stop = ""',
    '                # v1.21.34 [fix-53] 元层闭环清算优先于停止',
    '                if stop and entry == "all" and layer_no < rounds_n:',
    '                    try:',
    '                        _clo_pre = self._settle_meta()',
    '                    except Exception:',
    '                        _clo_pre = None',
    '                    if (_clo_pre is not None',
    '                            and not _clo_pre.get("clean", True)',
    '                            and _clo_pre.get("unsettled", 0) > 0):',
    '                        self.vp(f"   ⏸ 元层闭环未清算"',
    '                                f"（{_clo_pre[\'unsettled\']}/"',
    '                                f"{_clo_pre[\'total\']} 类对撞张力未交代），"',
    '                                f"推迟停止")',
    '                        stop = ""',
    '                if stop:',
    '                    view.stop_reason = stop',
    '                    self.vp(f"   ⏹ 螺旋停止（第 {layer_no} 圈）：{stop}")',
    '                    break',
])
_add("[fix-53] 元层闭环优先", _ANCHOR_MINR, _MINR_NEW)


# ============================================================
# [7] [fix-54] self-check 反馈闭环
# ============================================================
_ANCHOR_APPLY = (
    '        # 顶层结构合并\n'
    '        pool.merge(view.amps, view.threads, view.meta, view.probes)\n'
    '        # 双通道回流（只 entry=="1" 有内容）'
)
_APPLY_NEW = "\n".join([
    '        # 顶层结构合并',
    '        pool.merge(view.amps, view.threads, view.meta, view.probes)',
    '        # v1.21.34 [fix-54] self-check 反馈闭环',
    '        _sc = getattr(view, "self_check", None) or {}',
    '        if _sc:',
    '            _notes = []',
    '            if _sc.get("ing_rephrased"):',
    '                _notes.append("ing 被判定为复述")',
    '            _sc_c = _sc.get("suspicious_candidates") or []',
    '            _sc_a = _sc.get("suspicious_amps") or []',
    '            if len(_sc_c) >= 3:',
    '                _notes.append("可疑候选 " + str(_sc_c))',
    '            if len(_sc_a) >= 2:',
    '                _notes.append("可疑 & " + str(_sc_a))',
    '            if _notes:',
    '                pool.meta.append(',
    '                    "[上一圈 self-check 反馈] " + "；".join(_notes))',
    '        # 双通道回流（只 entry=="1" 有内容）',
])
_add("[fix-54] self-check 反馈", _ANCHOR_APPLY, _APPLY_NEW)


# ============================================================
# [8] [fix-55] 体力耗尽标记明确化
# ============================================================
_ANCHOR_HARDMAX = (
    '                if view is not None and rounds_n > 1:\n'
    '                    view.stop_reason = f"体力耗尽（hard_max={rounds_n} 圈走满）"\n'
    '                    self.vp(f"   ⏹ {view.stop_reason}")'
)
_HARDMAX_NEW = "\n".join([
    '                if view is not None and rounds_n > 1:',
    '                    view.stop_reason = (',
    '                        f"体力耗尽（hard_max={rounds_n} 圈走满，"',
    '                        f"未触发任何停止判据，是被截断不是自然停止）")',
    '                    self.vp(f"   ⏹ {view.stop_reason}")',
])
_add("[fix-55] 体力耗尽标记", _ANCHOR_HARDMAX, _HARDMAX_NEW)


# ============================================================
# 版本说明
# ============================================================
VERSION_MD_LINES = [
    "# 元 DGTF · v1.21.34 版本更新说明",
    "",
    "**发布日期**：2026-09-27  ",
    "**上一版本**：v1.21.33  ",
    "**类型**：v1.21.33 全跑暴露问题修复",
    "",
    "---",
    "",
    "## 一、背景",
    "",
    "v1.21.33 全跑（四层 4 圈）暴露 6 个问题：",
    "",
    "1. [fix-46] markers 过宽，元层描述 all 自身被误报为漂移（68%）；",
    "2. [fix-45] 元层饱和度判定直接停，导致闭环清算未完成；",
    "3. both 层 amp 阈值 0.55 偏严，77%/61%/57% 反复触发；",
    "4. 元层闭环未清算时仍停，4/6 类对撞张力未交代；",
    "5. self-check 诚实度提高但结论未反馈到下一圈；",
    "6. 体力耗尽与自然停止在日志上难区分。",
    "",
    "---",
    "",
    "## 二、改动清单",
    "",
    "### [fix-50] 回退 markers 扩展",
    "",
    "撤销 v1.21.33 加入的 all 前缀 markers（all 的 / all 中 / all 里 /",
    "all 自身 / all 作为）。理由：它们是误报源。元层描述 all 自身",
    "（如“all 中包含 X”“all 缺 X”）本来就是元层该输出的。",
    "",
    "### [fix-51] 元层饱和度降级为软判据",
    "",
    "元层饱和度判定 sat_verdict is False 时，不再直接推 idle_new_amp，",
    "只打印日志。研究层保持原逻辑。",
    "",
    "理由：元层的任务是消化对撞张力，不是累积结构。用饱和度判据停",
    "会导致闭环清算未完成。",
    "",
    "### [fix-52] both 层 amp 阈值单设",
    "",
    "entry==both 时 thr=0.65；entry 为 0/1 时 thr=0.75；all 时 0.55。",
    "",
    "理由：对撞层面对两个已完成的 view，候选本就是关系型，属性≠位置",
    "更普遍。0.55 偏严。",
    "",
    "### [fix-53] 元层闭环优先于停止",
    "",
    "元层停止理由触发时，先跑 _settle_meta 预检查。若 clean=False 且",
    "仍有未交代张力，推迟停止。",
    "",
    "### [fix-54] self-check 反馈闭环",
    "",
    "_apply_view_to_pool 里读取 view.self_check：",
    "- ing_rephrased=True",
    "- suspicious_candidates >= 3",
    "- suspicious_amps >= 2",
    "任一命中时，写一条 [上一圈 self-check 反馈] 到 pool.meta。",
    "下一圈 prompt 通过 pool.meta 能读到。",
    "",
    "### [fix-55] 体力耗尽标记明确化",
    "",
    "体力耗尽时 stop_reason 明确写：",
    "「体力耗尽（hard_max=N 圈走满，未触发任何停止判据，是被截断",
    "不是自然停止）」",
    "",
    "---",
    "",
    "## 三、配置变更",
    "",
    "无需改配置文件。所有改动都走默认值。",
    "",
    "---",
    "",
    "## 四、兼容性",
    "",
    "- 向后兼容：不改变任何函数签名；",
    "- 不改变宪法级原则；",
    "- 不影响单圈行为：单圈路径不变。",
    "",
    "---",
    "",
    "## 五、建议验证",
    "",
    "    python -m py_compile 元DGTF-V1.21.34.py",
    "    python 元DGTF-V1.21.34.py \"AI是否可以完成数字ic设计\" \\",
    "        --route 0,1,both,all --rounds 0:4,1:4,both:4,all:4",
    "",
    "观察：",
    "1. 元层是否不再出现 all_candidate_drift 高比例（[fix-50]）；",
    "2. 元层是否因为闭环未清算而多跑一圈（[fix-53]）；",
    "3. both 层 too_many_amp_candidates 是否更少触发（[fix-52]）；",
    "4. self-check 反馈是否在下一圈 pool 里出现（[fix-54]）；",
    "5. 体力耗尽时 stop_reason 是否明确标注被截断（[fix-55]）。",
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
                print("      期望片段（前 220 字）：")
                print("      " + old[:220].replace("\n", "\n      "))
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