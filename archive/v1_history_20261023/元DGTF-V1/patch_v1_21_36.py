#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF · v1.21.36 补丁脚本

- 不覆盖源文件
- 每应用一个补丁立即 compile 校验；坏补丁跳过并报告
- 生成新版本文件 + VERSION-1.21.36.md
"""
from __future__ import annotations
import argparse
from pathlib import Path

DEFAULT_SRC = "元DGTF-V1.21.35.py"
DEFAULT_DST = "元DGTF-V1.21.36.py"
DEFAULT_VERSION_FILE = "VERSION-1.21.36.md"

PATCHES = []


def _add(desc, old, new):
    PATCHES.append((desc, old, new))


# ============================================================
# [1] 版本号
# ============================================================
_add("版本号 1.21.35 -> 1.21.36",
     '__version__ = "1.21.35"',
     '__version__ = "1.21.36"')


# ============================================================
# [2] docstring 头部
# ============================================================
_ANCHOR_DOC = (
    "元 DGTF · v1.21.35\n\n"
    "v1.21.35 相对 v1.21.34 的改动（v1.21.34 全跑暴露问题修复）："
)
_DOC_NEW = "\n".join([
    "元 DGTF · v1.21.36",
    "",
    "v1.21.36 相对 v1.21.35 的改动（v1.21.35 全跑暴露问题修复）：",
    "",
    "  [fix-62] 元层闭环优先停止加严：",
    "           只有 unsettled 数量比上圈下降时才推迟停止；",
    "           连续 2 圈不下降则允许停止。",
    "  [fix-63] 修行层 stalled 判据修正：",
    "           无新增也算 stall（之前只在有新增但无推进时算）。",
    "  [fix-64] self-check 反复复述降级：",
    "           连续 2 圈 ing_rephrased 且可疑候选 >=6 时，",
    "           把 view.idle 置 True。",
    "  [fix-65] per_entry 生效日志：",
    "           调度开始时打印生效的 per_entry 覆盖，",
    "           避免 hard_max 等被本地配置悄悄覆盖。",
    "",
    "v1.21.35 相对 v1.21.34 的改动（v1.21.34 全跑暴露问题修复）：",
])
_add("docstring 头部加 v1.21.36 段", _ANCHOR_DOC, _DOC_NEW)


# ============================================================
# [3] [fix-64] MetaDGTF.__init__ 加 _rephrased_streak
# ============================================================
_ANCHOR_INIT = "\n".join([
    '        self.decidability_result: Dict[str, Any] = {}',
    '        self.dec_tracker: Optional[ChannelTracker] = None',
    '        self.und_tracker: Optional[ChannelTracker] = None',
])
_INIT_NEW = "\n".join([
    '        self.decidability_result: Dict[str, Any] = {}',
    '        self.dec_tracker: Optional[ChannelTracker] = None',
    '        self.und_tracker: Optional[ChannelTracker] = None',
    '        # v1.21.36 [fix-64] self-check 反复复述计数',
    '        self._rephrased_streak = 0',
])
_add("[fix-64] __init__ 加 _rephrased_streak", _ANCHOR_INIT, _INIT_NEW)


# ============================================================
# [4] [fix-64] _apply_view_to_pool 反复复述检测
# ============================================================
_ANCHOR_APPLY = "\n".join([
    '            if _notes:',
    '                _msg = "[上一圈 self-check 反馈] " + "；".join(_notes)',
    '                pool.meta.append(_msg)',
    '                # v1.21.35 [fix-59] 日志可见化',
    '                if getattr(self, "verbose", False):',
    '                    print(f"   📝 self-check 反馈写入池：{_msg[:120]}")',
])
_APPLY_NEW = "\n".join([
    '            if _notes:',
    '                _msg = "[上一圈 self-check 反馈] " + "；".join(_notes)',
    '                pool.meta.append(_msg)',
    '                # v1.21.35 [fix-59] 日志可见化',
    '                if getattr(self, "verbose", False):',
    '                    print(f"   📝 self-check 反馈写入池：{_msg[:120]}")',
    '            # v1.21.36 [fix-64] 反复复述视为 idle',
    '            if _sc.get("ing_rephrased") and len(_sc_c) >= 6:',
    '                self._rephrased_streak += 1',
    '            else:',
    '                self._rephrased_streak = 0',
    '            if self._rephrased_streak >= 2:',
    '                view.idle = True',
    '                if getattr(self, "verbose", False):',
    '                    print(f"   ⏸ self-check 反复复述"',
    '                          f"（连续 {self._rephrased_streak} 圈），"',
    '                          f"标记为空转")',
])
_add("[fix-64] 反复复述检测", _ANCHOR_APPLY, _APPLY_NEW)


# ============================================================
# [5] [fix-62] 循环状态加 _last_unsettled / _all_settle_streak
# ============================================================
_ANCHOR_LOOPSTATE = "\n".join([
    '            idle_new_amp = 0',
    '            idle_new_thread = 0',
    '            idle_stall = 0',
])
_LOOPSTATE_NEW = "\n".join([
    '            idle_new_amp = 0',
    '            idle_new_thread = 0',
    '            idle_stall = 0',
    '            # v1.21.36 [fix-62] 元层清算下降 streak',
    '            _last_unsettled = 999',
    '            _all_settle_streak = 0',
])
_add("[fix-62] 循环状态加元层清算 streak",
     _ANCHOR_LOOPSTATE, _LOOPSTATE_NEW)


# ============================================================
# [6] [fix-62] 元层闭环优先停止加严
# ============================================================
_ANCHOR_SETTLE = "\n".join([
    '                # v1.21.34 [fix-53] 元层闭环清算优先于停止',
    '                # v1.21.35 [fix-61] 扩展到 _total_rounds',
    '                if (stop and entry == "all"',
    '                        and layer_no < _total_rounds):',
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
])
_SETTLE_NEW = "\n".join([
    '                # v1.21.34 [fix-53] 元层闭环清算优先于停止',
    '                # v1.21.35 [fix-61] 扩展到 _total_rounds',
    '                # v1.21.36 [fix-62] 只有 unsettled 下降才允许推迟',
    '                if (stop and entry == "all"',
    '                        and layer_no < _total_rounds):',
    '                    try:',
    '                        _clo_pre = self._settle_meta()',
    '                    except Exception:',
    '                        _clo_pre = None',
    '                    if (_clo_pre is not None',
    '                            and not _clo_pre.get("clean", True)',
    '                            and _clo_pre.get("unsettled", 0) > 0):',
    '                        _cur_uns = int(_clo_pre.get("unsettled", 0))',
    '                        if _cur_uns < _last_unsettled:',
    '                            _all_settle_streak = 0',
    '                        else:',
    '                            _all_settle_streak += 1',
    '                        _last_unsettled = _cur_uns',
    '                        if _all_settle_streak < 2:',
    '                            self.vp(f"   ⏸ 元层闭环未清算"',
    '                                    f"（{_cur_uns}/"',
    '                                    f"{_clo_pre[\'total\']} 类张力，"',
    '                                    f"streak={_all_settle_streak}），"',
    '                                    f"推迟停止")',
    '                            stop = ""',
    '                        else:',
    '                            self.vp(f"   ⏹ 元层清算未下降"',
    '                                    f"（连续 {_all_settle_streak} 圈），"',
    '                                    f"不再推迟停止")',
])
_add("[fix-62] 元层闭环优先停止加严", _ANCHOR_SETTLE, _SETTLE_NEW)


# ============================================================
# [7] [fix-63] 修行层 stalled 判据修正
# ============================================================
_ANCHOR_STALL = "\n".join([
    '                acted = any(v for k, v in st.items()',
    '                            if k not in ("confirmed", "kept", "refined"))',
    '                stalled = bool(new_amps or new_threads) and not acted',
    '                stall_why = "池在长、判断没动" if stalled else ""',
    '                idle_new_amp = 0 if new_amps else idle_new_amp + 1',
    '                idle_new_thread = 0 if new_threads else idle_new_thread + 1',
    '                idle_stall = idle_stall + 1 if stalled else 0',
    '                sat_override = False',
])
_STALL_NEW = "\n".join([
    '                acted = any(v for k, v in st.items()',
    '                            if k not in ("confirmed", "kept", "refined"))',
    '                # v1.21.36 [fix-63] 修行层：无新增也算 stall',
    '                if entry == "0":',
    '                    stalled = ((not new_amps and not new_threads)',
    '                               or (bool(new_amps or new_threads)',
    '                                   and not acted))',
    '                    stall_why = "修行层无新增或无推进" if stalled else ""',
    '                else:',
    '                    stalled = bool(new_amps or new_threads) and not acted',
    '                    stall_why = "池在长、判断没动" if stalled else ""',
    '                idle_new_amp = 0 if new_amps else idle_new_amp + 1',
    '                idle_new_thread = 0 if new_threads else idle_new_thread + 1',
    '                idle_stall = idle_stall + 1 if stalled else 0',
    '                sat_override = False',
])
_add("[fix-63] 修行层 stalled 判据修正", _ANCHOR_STALL, _STALL_NEW)


# ============================================================
# [8] [fix-65] per_entry 生效日志
# ============================================================
_ANCHOR_PE = "\n".join([
    '        self.vp(f"\\n{\'─\'*60}\\n🎛 调度："',
    '                f"{\' → \'.join(_LAYER_LABEL[e] for e in dispatch[\'order\']) or \'（空）\'}"',
    '                f"　圈数上限 "',
    '                + ", ".join(f"{_LAYER_LABEL[e]}{rounds[e]}"',
    '                            for e in dispatch["order"]))',
])
_PE_NEW = "\n".join([
    '        self.vp(f"\\n{\'─\'*60}\\n🎛 调度："',
    '                f"{\' → \'.join(_LAYER_LABEL[e] for e in dispatch[\'order\']) or \'（空）\'}"',
    '                f"　圈数上限 "',
    '                + ", ".join(f"{_LAYER_LABEL[e]}{rounds[e]}"',
    '                            for e in dispatch["order"]))',
    '        # v1.21.36 [fix-65] per_entry 生效日志',
    '        _pe = (self.config.get("spiral") or {}).get("per_entry") or {}',
    '        if _pe:',
    '            _pe_parts = []',
    '            for _k, _v in _pe.items():',
    '                if isinstance(_v, dict) and _v:',
    '                    _kv = ", ".join(f"{kk}={vv}" for kk, vv in _v.items())',
    '                    _pe_parts.append(f"{_LAYER_LABEL.get(_k, _k)}[{_kv}]")',
    '            if _pe_parts:',
    '                self.vp("   ⚙️ per_entry 覆盖：" + "；".join(_pe_parts))',
])
_add("[fix-65] per_entry 生效日志", _ANCHOR_PE, _PE_NEW)


# ============================================================
# 版本说明
# ============================================================
VERSION_MD_LINES = [
    "# 元 DGTF · v1.21.36 版本更新说明",
    "",
    "**发布日期**：2026-09-27  ",
    "**上一版本**：v1.21.35  ",
    "**类型**：v1.21.35 全跑暴露问题修复",
    "",
    "---",
    "",
    "## 一、背景",
    "",
    "v1.21.35 全跑暴露 4 个问题：",
    "",
    "1. 元层多跑 7 圈但清算无进展，资源浪费；",
    "2. 修行层无停止判据，只能靠体力耗尽；",
    "3. 元层反复复述时没有降级机制；",
    "4. 本地 per_entry 覆盖不可见。",
    "",
    "---",
    "",
    "## 二、改动清单",
    "",
    "### [fix-62] 元层闭环优先停止加严",
    "",
    "元层闭环未清算时，只有 unsettled 数量比上圈下降，才允许推迟停止。",
    "连续 2 圈不下降，直接允许停止。",
    "",
    "理由：v1.21.35 元层从 12 圈扩到 14 圈，但 unsettled 一直在 1/6 不动，",
    "多跑的 7 圈全是换措辞复述，无实际收益。",
    "",
    "### [fix-63] 修行层 stalled 判据修正",
    "",
    "修行层 stalled 定义改为：无新增 或 有新增但无推进。",
    "",
    "理由：v1.21.35 修行层第 3/4 圈完全无新增，但 stalled 只判有新增",
    "无推进，所以 idle_stall 被重置，停止判据无法触发。",
    "",
    "### [fix-64] self-check 反复复述降级",
    "",
    "连续 2 圈 self-check 判 ing_rephrased=True 且可疑候选 >= 6 时，",
    "把 view.idle 置 True。",
    "",
    "理由：v1.21.35 元层第 8-14 圈 self-check 反复标 ing 复述，",
    "但没有触发任何降级动作。",
    "",
    "### [fix-65] per_entry 生效日志",
    "",
    "调度开始时打印生效的 per_entry 覆盖。",
    "",
    "理由：v1.21.35 修行层日志显示 hard_max=4，",
    "但 DEFAULT 是 6，说明本地 config 覆盖但不可见。",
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
    "- 不影响单圈行为。",
    "",
    "---",
    "",
    "## 五、建议验证",
    "",
    "    python -m py_compile 元DGTF-V1.21.36.py",
    "    python 元DGTF-V1.21.36.py \AI是否可以完成数字ic设计\ \\",
    "        --route 0,1,both,all --rounds 0:4,1:4,both:4,all:4",
    "",
    "观察：",
    "1. 元层是否在 unsettled 不下降时更早停（[fix-62]）；",
    "2. 修行层是否不再全靠体力耗尽（[fix-63]）；",
    "3. 元层反复复述时是否被标记为空转（[fix-64]）；",
    "4. 调度开始时是否打印 per_entry 覆盖（[fix-65]）。",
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