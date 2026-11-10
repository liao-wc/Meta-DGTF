#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch_v1_21_48.py

把 v1.21.47 升级到 v1.21.48

本次三个补丁打包：

  [fix-87] 撤回 fix-84（元层 ing 硬约束）：
           v1.21.47 元层 ing 复述率没有下降（5 圈里 4 圈被 fix-72 v3
           判定为复述）。元层 ing 的材料本身（all vs 局部）就与上游
           view 高度重叠，prompt 层面的硬约束对元层无效。
           接受"元层 ing 复述是常态"——退回 fix-72 v3 的设计意图。
           保留 fix-83（对撞层硬约束，有效）。

  [fix-88] fix-85 降级：
           a. max_uncovered_pushes 从 2 降到 1。
           b. 加"未深入方向数量在减少才推迟"判据。
           理由：v1.21.47 过度延迟——修行层 10 圈、对撞层 9 圈，
           多跑主要在重复已走过的路径。根因是 untouched 一直 10-12 条，
           "还有方向没走"这条判据永远为真，fix-85 永远推迟。

  [fix-89] fix-86 修行层探针 covers 诊断日志：
           v1.21.47 修行层从未出现 '✓ covers=' 打印，无法判断
           是"模型没输出 covers"还是"输出了空数组"。
           加诊断日志区分三种情况：
             - covers 字段缺失（模型未输出）
             - covers 类型非 list
             - covers 是 list（打印 raw + parsed）

  [注] fix-86d 在 v1.21.47 上实际只改到了研究层/元层，
       修行层的打印段从来没有 covers。本次 fix-89b 直接新增。

用法:
  python patch_v1_21_48.py --src 元DGTF-V1.21.47.py --dst 元DGTF-V1.21.48.py
  python patch_v1_21_48.py --src 元DGTF-V1.21.47.py --dst 元DGTF-V1.21.48.py --force
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


# ============================================================
# 版本头
# ============================================================
VERSION_OLD = '__version__ = "1.21.47"'
VERSION_NEW = '__version__ = "1.21.48"'

DOC_VERSION_OLD = '元 DGTF · v1.21.47'
DOC_VERSION_NEW = (
    '元 DGTF · v1.21.48\n'
    '\n'
    'v1.21.48 相对 v1.21.47 的改动（v1.21.47 全跑暴露问题修复）：\n'
    '\n'
    '  [fix-87] 撤回 fix-84（元层 ing 硬约束）：\n'
    '           v1.21.47 元层 ing 复述率没有下降（5 圈里 4 圈被\n'
    '           fix-72 v3 判定为复述）。元层 ing 的材料本身\n'
    '           （all vs 局部）就与上游 view 高度重叠，prompt\n'
    '           层面的硬约束对元层无效。接受"元层 ing 复述是常态"\n'
    '           ——退回 fix-72 v3 的设计意图。保留 fix-83（对撞层，有效）。\n'
    '\n'
    '  [fix-88] fix-85 降级：\n'
    '           a. max_uncovered_pushes 从 2 降到 1。\n'
    '           b. 加"未深入方向数量在减少才推迟"判据。\n'
    '           理由：v1.21.47 过度延迟——修行层 10 圈、对撞层 9 圈，\n'
    '           多跑主要在重复已走过的路径。根因是 untouched 一直\n'
    '           10-12 条，"还有方向没走"这条判据永远为真，\n'
    '           fix-85 永远推迟。\n'
    '\n'
    '  [fix-89] fix-86 修行层探针 covers 诊断日志：\n'
    '           v1.21.47 修行层从未出现 "✓ covers=" 打印，无法判断\n'
    '           是"模型没输出 covers"还是"输出了空数组"。加诊断日志\n'
    '           区分三种情况：字段缺失 / 类型非 list / 是 list。'
)


# ============================================================
# [fix-87] 撤回 fix-84（元层 ing 硬约束）
# ============================================================
FIX_87_OLD = (
    '        # v1.21.46 [fix-83] 对撞层 ing 硬约束：禁止逐句复述上游\n'
    '        # v1.21.47 [fix-84] 扩展到元层（all）：\n'
    '        #   理由：v1.21.46 元层 ing 复述率仍偏高（8% → 13%），\n'
    '        #   元层 ing 是"整体 vs 局部对撞"，也容易复述上游 view。\n'
    '        _fix83_block = ""\n'
    '        if self.entry == "both":\n'
    '            _fix83_block = (\n'
    '                "\\n【★ v1.21.46 硬约束 · 对撞层专用】\\n"\n'
    '                "本次对撞的输出里，每一句话都必须包含两个 view "\n'
    '                "都没有单独说过的话。\\n"\n'
    '                "禁止逐句复述上游 view 的 manifest / collision。\\n"\n'
    '                "若发现自己在重复上游的话，立刻停笔，改写成对撞新生成的句子。\\n"\n'
    '                "宁可短，也不要复述。\\n"\n'
    '            )\n'
    '        elif self.entry == "all":\n'
    '            _fix83_block = (\n'
    '                "\\n【★ v1.21.47 硬约束 · 元层专用】\\n"\n'
    '                "本次元层输出的每一句话，都必须包含各个局部 view "\n'
    '                "都没有单独说过的话。\\n"\n'
    '                "禁止逐句复述上游 view 的 manifest / collision。\\n"\n'
    '                "禁止把局部 view 的话原封不动搬进元层输出。\\n"\n'
    '                "若发现自己在重复上游的话，立刻停笔，改写成"\n'
    '                "整体·局部对撞新生成的句子。\\n"\n'
    '                "宁可短，也不要复述。\\n"\n'
    '            )'
)

FIX_87_NEW = (
    '        # v1.21.46 [fix-83] 对撞层 ing 硬约束：禁止逐句复述上游\n'
    '        # v1.21.48 [fix-87] 撤回 fix-84（元层硬约束）：\n'
    '        #   理由：v1.21.47 元层 ing 复述率没有下降（5 圈里 4 圈\n'
    '        #   被 fix-72 v3 判定为复述），且元层 ing 的材料本身\n'
    '        #   （all vs 局部）就与上游 view 高度重叠，prompt 层面的\n'
    '        #   硬约束对元层无效。接受"元层 ing 复述是常态"——\n'
    '        #   退回 fix-72 v3 的设计意图。保留 fix-83（对撞层，有效）。\n'
    '        _fix83_block = ""\n'
    '        if self.entry == "both":\n'
    '            _fix83_block = (\n'
    '                "\\n【★ v1.21.46 硬约束 · 对撞层专用】\\n"\n'
    '                "本次对撞的输出里，每一句话都必须包含两个 view "\n'
    '                "都没有单独说过的话。\\n"\n'
    '                "禁止逐句复述上游 view 的 manifest / collision。\\n"\n'
    '                "若发现自己在重复上游的话，立刻停笔，改写成对撞新生成的句子。\\n"\n'
    '                "宁可短，也不要复述。\\n"\n'
    '            )'
)


# ============================================================
# [fix-88a] 初始化 _prev_missed_n
# ============================================================
FIX_88A_OLD = (
    '            # v1.21.42 [fix-73 v4] 改用层内局部变量，彻底避免跨层污染\n'
    '            uncovered_streak = 0'
)

FIX_88A_NEW = (
    '            # v1.21.42 [fix-73 v4] 改用层内局部变量，彻底避免跨层污染\n'
    '            uncovered_streak = 0\n'
    '            # v1.21.48 [fix-88b] 上一圈未深入方向数\n'
    '            #   （用于判断"方向数是否在减少"）\n'
    '            _prev_missed_n = 0'
)


# ============================================================
# [fix-88b] fix-85 守卫降级
# ============================================================
FIX_88B_OLD = (
    '                # v1.21.47 [fix-85] 未深入方向统一守卫（覆盖所有停止路径）\n'
    '                #   理由：v1.21.46 里 uncovered 检查只挂在"自然安住"\n'
    '                #   路径上，其他路径（fix-72 v4、无新 &、无线头、\n'
    '                #   双通道收敛）不检查。v1.21.46 元层第 3 圈 fix-73 v4\n'
    '                #   检测到 15 条未深入方向，但 fix-72 v4 已先停，拦不住。\n'
    '                #   修法：把 uncovered 检查挪到 stop_reasons 收集完成后，\n'
    '                #   作为统一守卫。若未深入方向未消，推迟停止（最多 N 次）。\n'
    '                #   适用所有 entry（含修行层，前提是修行层探针给出 covers）。\n'
    '                if stop_reasons and rounds_n > 1:\n'
    '                    _missed_all = self._check_uncovered_directions(view)\n'
    '                    if _missed_all:\n'
    '                        uncovered_streak += 1\n'
    '                        _max_push = int(sp.get(\n'
    '                            "max_uncovered_pushes", 2))\n'
    '                        if uncovered_streak <= _max_push:\n'
    '                            if getattr(self, "verbose", False):\n'
    '                                print(f"   ⚠️ [fix-85] "\n'
    '                                      f"{len(_missed_all)} 条未深入方向"\n'
    '                                      f"（第 {uncovered_streak}/"\n'
    '                                      f"{_max_push} 次），"\n'
    '                                      f"推迟停止")\n'
    '                                for _m in _missed_all[:3]:\n'
    '                                    print(f"      · {_m}")\n'
    '                            stop_reasons = []\n'
    '                        else:\n'
    '                            if getattr(self, "verbose", False):\n'
    '                                print(f"   ⚠️ [fix-85] 未深入方向连续 "\n'
    '                                      f"{uncovered_streak} 次未消，"\n'
    '                                      f"放行停止")\n'
    '                    else:\n'
    '                        uncovered_streak = 0'
)

FIX_88B_NEW = (
    '                # v1.21.47 [fix-85] 未深入方向统一守卫（覆盖所有停止路径）\n'
    '                # v1.21.48 [fix-88b] 降级：\n'
    '                #   a. max_uncovered_pushes 2 → 1；\n'
    '                #   b. 加"未深入方向数量在减少才推迟"判据。\n'
    '                #   理由：v1.21.47 过度延迟——修行层 10 圈、\n'
    '                #   对撞层 9 圈，多跑主要在重复已走过的路径。\n'
    '                #   根因是 untouched 一直 10-12 条，"还有方向没走"\n'
    '                #   这条判据永远为真，fix-85 永远推迟。\n'
    '                if stop_reasons and rounds_n > 1:\n'
    '                    _missed_all = self._check_uncovered_directions(view)\n'
    '                    _cur_missed_n = len(_missed_all)\n'
    '                    if _missed_all:\n'
    '                        uncovered_streak += 1\n'
    '                        _max_push = int(sp.get(\n'
    '                            "max_uncovered_pushes", 1))\n'
    '                        _decreasing = (_cur_missed_n < _prev_missed_n)\n'
    '                        if uncovered_streak <= _max_push and _decreasing:\n'
    '                            if getattr(self, "verbose", False):\n'
    '                                print(f"   ⚠️ [fix-88b] "\n'
    '                                      f"{_cur_missed_n} 条未深入方向"\n'
    '                                      f"（上次 {_prev_missed_n}，"\n'
    '                                      f"减少中，"\n'
    '                                      f"第 {uncovered_streak}/"\n'
    '                                      f"{_max_push} 次），"\n'
    '                                      f"推迟停止")\n'
    '                                for _m in _missed_all[:3]:\n'
    '                                    print(f"      · {_m}")\n'
    '                            stop_reasons = []\n'
    '                        else:\n'
    '                            if getattr(self, "verbose", False):\n'
    '                                _why = []\n'
    '                                if uncovered_streak > _max_push:\n'
    '                                    _why.append(\n'
    '                                        f"已达上限 {_max_push}")\n'
    '                                if not _decreasing:\n'
    '                                    _why.append(\n'
    '                                        f"方向数未减少"\n'
    '                                        f"（{_prev_missed_n}"\n'
    '                                        f"→{_cur_missed_n}）")\n'
    '                                print(f"   ⚠️ [fix-88b] "\n'
    '                                      f"未深入方向 "\n'
    '                                      f"{_cur_missed_n} 条，"\n'
    '                                      f"放行停止"\n'
    '                                      f"（{chr(59).join(_why)}）")\n'
    '                        _prev_missed_n = _cur_missed_n\n'
    '                    else:\n'
    '                        uncovered_streak = 0\n'
    '                        _prev_missed_n = 0'
)


# ============================================================
# [fix-89a] 修行层探针解析段加 covers 诊断日志
# ============================================================
FIX_89A_OLD = (
    '            # v1.21.47 [fix-86] 解析 covers\n'
    '            covers_raw = p.get("covers") or []\n'
    '            covers: List[str] = []\n'
    '            if isinstance(covers_raw, list):\n'
    '                for c in covers_raw:\n'
    '                    s = str(c).strip()\n'
    '                    if s:\n'
    '                        covers.append(s[:40])\n'
    '            out.append({"question": q, "link": link,\n'
    '                        "expected_gain": round(gain, 2),\n'
    '                        "covers": covers})'
)

FIX_89A_NEW = (
    '            # v1.21.47 [fix-86] 解析 covers\n'
    '            # v1.21.48 [fix-89] 加诊断：区分"模型没输出 covers"\n'
    '            #   与"输出了空数组"\n'
    '            covers_raw = p.get("covers")  # 不默认 []，保留 None\n'
    '            covers: List[str] = []\n'
    '            if isinstance(covers_raw, list):\n'
    '                for c in covers_raw:\n'
    '                    s = str(c).strip()\n'
    '                    if s:\n'
    '                        covers.append(s[:40])\n'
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
    '                        f"{covers_raw} → parsed={covers}")\n'
    '            out.append({"question": q, "link": link,\n'
    '                        "expected_gain": round(gain, 2),\n'
    '                        "covers": covers})'
)


# ============================================================
# [fix-89b] 修行层探针打印段加 covers（修正版）
# ============================================================
# 修正原因：v1.21.47 修行层打印段**没有** covers 打印。
#   fix-86d 在上一版只改到了研究层/元层，修行层从未被正确应用。
#   所以这里的 OLD 是修行层实际的样子（不带 covers）。
# 右边界 "🤝 碰了：" 是修行层独有文案：
#   - 研究层是 "🤝 推进："
#   - 对撞层是 "⚖️ 裁决张力："
#   - 元层是   "🤝 元决策："
FIX_89B_OLD = (
    '        for p in out:\n'
    '            self.vp(f"   🌱 {p[\'question\']}")\n'
    '            self.vp(f"      ↩ 回来：{p[\'link\']}｜增益{p[\'expected_gain\']}")\n'
    '        for e in view.engagements:\n'
    '            self.vp(f"   🤝 碰了：{e[\'target\']}（{e[\'how\']}）")'
)

FIX_89B_NEW = (
    '        for p in out:\n'
    '            self.vp(f"   🌱 {p[\'question\']}")\n'
    '            self.vp(f"      ↩ 回来：{p[\'link\']}｜增益{p[\'expected_gain\']}")\n'
    '            # v1.21.48 [fix-89] 明确区分 covers 空与非空\n'
    '            _cov = p.get("covers") or []\n'
    '            if _cov:\n'
    '                self.vp(f"      ✓ covers={_cov}")\n'
    '            else:\n'
    '                self.vp(f"      ✗ covers=（空，模型未输出或输出为空）")\n'
    '        for e in view.engagements:\n'
    '            self.vp(f"   🤝 碰了：{e[\'target\']}（{e[\'how\']}）")'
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
    ap = argparse.ArgumentParser(description="v1.21.47 → v1.21.48 patch")
    ap.add_argument("--src", required=True, help="源文件（v1.21.47）")
    ap.add_argument("--dst", required=True, help="目标文件（v1.21.48）")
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
        print("[X] 版本号替换失败，终止（确认源文件是 v1.21.47）")
        sys.exit(1)

    text, ok, msg = apply_patch(text, "doc-头版本号", DOC_VERSION_OLD,
                                 DOC_VERSION_NEW, args.force)
    print(f"  {msg}")

    # ---- 五个 fix 段 ----
    fixes = [
        ("fix-87 撤回 fix-84（元层 ing 硬约束）",
         FIX_87_OLD, FIX_87_NEW),
        ("fix-88a 初始化 _prev_missed_n",
         FIX_88A_OLD, FIX_88A_NEW),
        ("fix-88b fix-85 守卫降级",
         FIX_88B_OLD, FIX_88B_NEW),
        ("fix-89a 修行层探针 covers 诊断日志（解析段）",
         FIX_89A_OLD, FIX_89A_NEW),
        ("fix-89b 修行层探针 covers 空/非空区分（打印段）",
         FIX_89B_OLD, FIX_89B_NEW),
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
    print(f"  python {dst.name} '我们在所处的世界中所看所听所感是全息投影吗'")


if __name__ == "__main__":
    main()