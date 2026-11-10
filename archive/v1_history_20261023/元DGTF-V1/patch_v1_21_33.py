#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF · v1.21.33 补丁脚本（v1.21.32 全跑暴露问题修复）

- 不覆盖源文件
- 每应用一个补丁立即 compile 校验；坏补丁跳过并报告
- 生成新版本文件 + VERSION-1.21.33.md
"""
from __future__ import annotations
import argparse
from pathlib import Path

DEFAULT_SRC = "元DGTF-V1.21.32.py"
DEFAULT_DST = "元DGTF-V1.21.33.py"
DEFAULT_VERSION_FILE = "VERSION-1.21.33.md"

PATCHES = []


def _add(desc, old, new, multi=False):
    PATCHES.append((desc, old, new, multi))


# ============================================================
# [1] 版本号
# ============================================================
_add("版本号 1.21.32 -> 1.21.33",
     '__version__ = "1.21.32"',
     '__version__ = "1.21.33"')


# ============================================================
# [2] docstring 头部加 v1.21.33 段
# ============================================================
_ANCHOR_DOC = "元 DGTF · v1.21.32\n\nv1.21.32 相对 v1.21.31 的改动："
_DOC_NEW = "\n".join([
    "元 DGTF · v1.21.33",
    "",
    "v1.21.33 相对 v1.21.32 的改动（v1.21.32 全跑暴露问题修复）：",
    "",
    "  [fix-44] amp 占比深究：both/all 层 amp 占比 > 0.55 时，",
    "           self-check 追加专门判断（结构性一致 vs 判断塌缩）。",
    '  [fix-45] 结构饱和度检查扩到元层：entry in ("1", "all")。',
    "  [fix-46] all 层候选漂移 markers 扩展：",
    "           补上 all 的 / all 中 / all 里 / all 自身 / all 作为。",
    '  [fix-47] 收敛打印加"连续 N 圈"：可判定/不可判定通道均可查。',
    "  [fix-48] 跨圈二次去重收紧：overlap_thr 0.65 -> 0.70。",
    "  [fix-49] amp 占比阈值收紧：both/all 层 0.50 -> 0.55。",
    "",
    "v1.21.32 相对 v1.21.31 的改动：",
])
_add("docstring 头部加 v1.21.33 段", _ANCHOR_DOC, _DOC_NEW)


# ============================================================
# [3] _all_candidate_drift_rate markers 扩展
# ============================================================
_ANCHOR_MARKERS = (
    '        "多个 view", "三个 view", "四个 view",\n'
    '    )'
)
_MARKERS_NEW = (
    '        "多个 view", "三个 view", "四个 view",\n'
    '        "all 的", "all 中", "all 里", "all 自身", "all 作为",\n'
    '    )'
)
_add("all_candidate_drift markers 扩展", _ANCHOR_MARKERS, _MARKERS_NEW)


# ============================================================
# [4] overlap_thr 全局 0.65 -> 0.70（1 处定义 + 3 处调用）
# ============================================================
_add("overlap_thr 0.65 -> 0.70（全部出现处）",
     "overlap_thr=0.65",
     "overlap_thr=0.70",
     multi=True)


# ============================================================
# [5] 可判定通道收敛打印加"连续 N 圈"
# ============================================================
_ANCHOR_DEC_CONV_LOG = (
    '                self.vp(f"   📗 可判定通道收敛"\n'
    '                        f"（第 {layer_no} 圈，cov={effective_cov:.0%}）")'
)
_DEC_CONV_LOG_NEW = (
    '                self.vp(f"   📗 可判定通道收敛"\n'
    '                        f"（第 {layer_no} 圈，cov={effective_cov:.0%}，"\n'
    '                        f"连续 {self._dec_conv_streak} 圈）")'
)
_add("dec 收敛打印加连续 N 圈", _ANCHOR_DEC_CONV_LOG, _DEC_CONV_LOG_NEW)


# ============================================================
# [6] 不可判定通道收敛打印加"连续 N 圈"
# ============================================================
_ANCHOR_UND_CONV_LOG = (
    '            self.vp(f"   📘 不可判定通道收敛（第 {layer_no} 圈）")'
)
_UND_CONV_LOG_NEW = (
    '            self.vp(f"   📘 不可判定通道收敛（第 {layer_no} 圈，"\n'
    '                    f"连续 {self._und_conv_streak} 圈）")'
)
_add("und 收敛打印加连续 N 圈", _ANCHOR_UND_CONV_LOG, _UND_CONV_LOG_NEW)


# ============================================================
# [7] 结构饱和度检查扩到元层
# ============================================================
_ANCHOR_SAT_ENTRY = (
    '                        and new_amps\n'
    '                        and entry == "1"):'
)
_SAT_ENTRY_NEW = (
    '                        and new_amps\n'
    '                        and entry in ("1", "all")):'
)
_add("结构饱和度检查扩到元层", _ANCHOR_SAT_ENTRY, _SAT_ENTRY_NEW)


# ============================================================
# [8] amp 占比阈值 0.50 -> 0.55
# ============================================================
_add("amp 占比阈值 0.50 -> 0.55",
     'thr = 0.75 if self.entry in ("0", "1") else 0.5',
     'thr = 0.75 if self.entry in ("0", "1") else 0.55')


# ============================================================
# [9] self-check schema 加 amp_ratio_verdict
# ============================================================
_ANCHOR_SCHEMA = (
    "            '\"view_verdict\":\"≤60字\",'\n"
    "            '\"notes\":\"≤80字\"}'"
)
_SCHEMA_NEW = (
    "            '\"view_verdict\":\"≤60字\",'\n"
    "            '\"amp_ratio_verdict\":\"≤40字\",'\n"
    "            '\"notes\":\"≤80字\"}'"
)
_add("self-check schema 加 amp_ratio_verdict", _ANCHOR_SCHEMA, _SCHEMA_NEW)


# ============================================================
# [10] self-check 返回值加 amp_ratio_verdict
# ============================================================
_ANCHOR_RET = (
    '            "view_verdict": str(data.get("view_verdict", ""))[:200],\n'
    '            "notes": str(data.get("notes", ""))[:200],'
)
_RET_NEW = (
    '            "view_verdict": str(data.get("view_verdict", ""))[:200],\n'
    '            "amp_ratio_verdict": str(data.get("amp_ratio_verdict", ""))[:200],\n'
    '            "notes": str(data.get("notes", ""))[:200],'
)
_add("self-check 返回值加 amp_ratio_verdict", _ANCHOR_RET, _RET_NEW)


# ============================================================
# [11] self-check user 加 amp 深究请求
# ============================================================
_ANCHOR_USER_END = (
    "            f\"{', '.join(view.quality_flags) or '（无）'}\\n\"\n"
    "        )"
)
_USER_END_NEW = (
    "            f\"{', '.join(view.quality_flags) or '（无）'}\\n\"\n"
    "        )\n"
    "        # v1.21.33 [fix-44] amp 占比深究\n"
    "        if any(\"too_many_amp_candidates\" in f for f in view.quality_flags):\n"
    "            user += (\n"
    "                \"\\n\\n【★ 深究请求】本轮 amp 候选占比偏高。请专门判断：\\n\"\n"
    "                \"  这是结构性一致（& 候选从不同角度指向同一结构），\\n\"\n"
    "                \"  还是判断塌缩（属性与位置机械全反）？\\n\"\n"
    "                \"  把结论写进 amp_ratio_verdict（≤40字）。\\n\"\n"
    "            )"
)
_add("self-check user 加 amp 深究请求", _ANCHOR_USER_END, _USER_END_NEW)


# ============================================================
# [12] save_result 输出 amp_ratio_verdict
# ============================================================
_ANCHOR_SAVE_SC = (
    "                if sc.get(\"view_verdict\"):\n"
    "                    f.write(f\"- view 评价：{sc['view_verdict']}\\n\")\n"
    "                if sc.get(\"notes\"):"
)
_SAVE_SC_NEW = (
    "                if sc.get(\"view_verdict\"):\n"
    "                    f.write(f\"- view 评价：{sc['view_verdict']}\\n\")\n"
    "                if sc.get(\"amp_ratio_verdict\"):\n"
    "                    f.write(f\"- amp 占比判断：{sc['amp_ratio_verdict']}\\n\")\n"
    "                if sc.get(\"notes\"):"
)
_add("save_result 输出 amp_ratio_verdict", _ANCHOR_SAVE_SC, _SAVE_SC_NEW)


# ============================================================
# 版本说明
# ============================================================
VERSION_MD_LINES = [
    "# 元 DGTF · v1.21.33 版本更新说明",
    "",
    "**发布日期**：2026-09-27  ",
    "**上一版本**：v1.21.32  ",
    "**类型**：v1.21.32 全跑暴露问题修复",
    "",
    "---",
    "",
    "## 一、背景",
    "",
    "v1.21.32 全跑（四层 4 圈）暴露 6 个问题：",
    "",
    "1. amp 占比告警只打消息，没有挂钩深究动作；",
    "2. 结构饱和度检查只对研究层触发，元层换措辞重复未被拦；",
    "3. all 层候选漂移 markers 太窄，元层自我描述未算作漂移；",
    "4. [fix-42] 收敛打印未写“连续 N 圈”；",
    "5. 跨圈二次去重强度不够，语义重复仍大量残留；",
    "6. amp 占比阈值 0.50 偏松。",
    "",
    "---",
    "",
    "## 二、改动清单",
    "",
    "### [fix-44] amp 占比深究",
    "",
    "- self-check 返回值加 amp_ratio_verdict 字段；",
    "- self-check 的 schema 加 amp_ratio_verdict；",
    "- 当 quality_flags 里出现 too_many_amp_candidates 时，",
    "  user prompt 追加【★ 深究请求】，让 LLM 明确判",
    "  “结构性一致”还是“判断塌缩”。",
    "",
    "### [fix-45] 结构饱和度检查扩到元层",
    "",
    '触发条件从 entry == "1" 改为 entry in ("1", "all")。',
    "",
    "理由：元层的“整体≠部分之和”也是结构累积，也容易出现",
    "换措辞重复；本次全跑元层三次收束是同一洞见的三种表述，",
    "但机制未察觉。",
    "",
    "### [fix-46] all 层候选漂移 markers 扩展",
    "",
    "markers 增加：all 的 / all 中 / all 里 / all 自身 / all 作为。",
    "",
    "理由：本次全跑元层候选大量以“all 的 X”开头，属于对 all 的",
    "元描述而非 all 自身的显形，但当前 markers 未命中。",
    "",
    "### [fix-47] 收敛打印加“连续 N 圈”",
    "",
    "可判定/不可判定通道收敛打印，补上“连续 {streak} 圈”。",
    "",
    "### [fix-48] 跨圈二次去重收紧",
    "",
    "overlap_thr 从 0.65 提到 0.70（1 处定义 + 3 处调用）。",
    "",
    "理由：本次全跑修行层候选 41→36 只压掉 5 条，语义重复仍大量残留。",
    "",
    "### [fix-49] amp 占比阈值收紧",
    "",
    "both/all 层 amp 比例阈值从 0.50 提到 0.55。",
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
    "    python -m py_compile 元DGTF-V1.21.33.py",
    "    python 元DGTF-V1.21.33.py \"AI是否可以完成数字ic设计\" \\",
    "        --route 0,1,both,all --rounds 0:4,1:4,both:4,all:4",
    "",
    "观察：",
    "1. 元层是否出现“结构饱和度判断”：说明 [fix-45] 生效；",
    "2. 元层是否出现 all_candidate_drift：说明 [fix-46] 生效；",
    "3. both/all 层 amp 占比告警是否更少：说明 [fix-49] 生效；",
    "4. 收敛打印是否带“连续 N 圈”：说明 [fix-47] 生效；",
    "5. 修行/对撞/元层合并后候选是否压得更低：说明 [fix-48] 生效。",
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
    for i, (desc, old, new, multi) in enumerate(PATCHES, 1):
        cnt = text.count(old)
        if cnt == 0:
            failed.append((i, desc, "锚点未找到"))
            if verbose:
                print("  [{}] {} -> 跳过（锚点未找到）".format(i, desc))
                print("      期望片段（前 200 字）：")
                print("      " + old[:200].replace("\n", "\n      "))
            continue
        if not multi and cnt > 1:
            failed.append((i, desc, "锚点不唯一 x{}".format(cnt)))
            if verbose:
                print("  [{}] {} -> 跳过（锚点 x{}）".format(i, desc, cnt))
            continue
        candidate = (text.replace(old, new) if multi
                     else text.replace(old, new, 1))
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
            extra = " (x{})".format(cnt) if multi else ""
            print("  [{}] {} -> OK{}".format(i, desc, extra))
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