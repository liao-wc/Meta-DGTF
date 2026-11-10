#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch_v1_21_46.py

把 v1.21.45 升级到 v1.21.46

本次三个补丁打包：

  [fix-81] 对撞层 min_rounds = 3
           理由：v1.21.45 对撞层 2 圈就停（fix-72 v4 抢跑），
           soft_max=5 未获验证机会。给对撞层一个最低圈数，
           让"摊开→深入→收束"至少走完一轮。

  [fix-82] fix-72 v4 触发前检查 soft_max
           理由：v1.21.45 里 fix-72 v4 的 stop_reasons 追加在最优先位置，
           不受 soft_max 约束。对撞层/元层在 soft_max 之前就因 ing 复述
           停下，剥夺了深入机会。修法：soft_max 之前不触发。

  [fix-83] 对撞层 ing prompt 加硬约束：禁止逐句复述上游
           理由：v1.21.45 对撞层 self_check 反复报 ing_rephrased=True，
           可疑候选 13 条。ing 大量复述上游 view 的 manifest/collision。
           修法：在 system prompt 里加一段对撞层专用硬约束。

用法:
  python patch_v1_21_46.py --src 元DGTF-V1.21.45.py --dst 元DGTF-V1.21.46.py
  python patch_v1_21_46.py --src 元DGTF-V1.21.45.py --dst 元DGTF-V1.21.46.py --force
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


# ============================================================
# 版本头
# ============================================================
VERSION_OLD = '__version__ = "1.21.45"'
VERSION_NEW = '__version__ = "1.21.46"'

DOC_VERSION_OLD = '元 DGTF · v1.21.36'
DOC_VERSION_NEW = (
    '元 DGTF · v1.21.46\n'
    '\n'
    'v1.21.46 相对 v1.21.45 的改动（v1.21.45 全跑暴露问题修复）：\n'
    '\n'
    '  [fix-81] 对撞层 min_rounds = 3：\n'
    '           v1.21.45 对撞层 2 圈就停（fix-72 v4 抢跑），\n'
    '           soft_max=5 未获验证机会。给对撞层一个最低圈数，\n'
    '           让"摊开→深入→收束"至少走完一轮。\n'
    '\n'
    '  [fix-82] fix-72 v4 触发前检查 soft_max：\n'
    '           v1.21.45 里 fix-72 v4 的 stop_reasons 追加在最优先位置，\n'
    '           不受 soft_max 约束。对撞层/元层在 soft_max 之前就因 ing 复述\n'
    '           停下，剥夺了深入机会。修法：soft_max 之前不触发。\n'
    '\n'
    '  [fix-83] 对撞层 ing prompt 加硬约束：禁止逐句复述上游：\n'
    '           v1.21.45 对撞层 self_check 反复报 ing_rephrased=True，\n'
    '           可疑候选 13 条。ing 大量复述上游 view 的 manifest/collision。\n'
    '           修法：在 system prompt 里加一段对撞层专用硬约束。'
)


# ============================================================
# [fix-81] 对撞层 min_rounds = 3
# ============================================================
FIX_81_OLD = (
    '        "min_rounds": {\n'
    '            "0": 0,\n'
    '            "1": 2,\n'
    '            "both": 0,\n'
    '            "all": 0,\n'
    '        },'
)

FIX_81_NEW = (
    '        "min_rounds": {\n'
    '            "0": 0,\n'
    '            "1": 2,\n'
    '            "both": 3,\n'
    '            "all": 0,\n'
    '        },'
)


# ============================================================
# [fix-82] fix-72 v4 触发前检查 soft_max
# ============================================================
FIX_82_OLD = (
    '                _mi_from_view = getattr(view, "_meta_idle_streak", 0)\n'
    '                _mi_effective = max(meta_idle_streak, _mi_from_view)\n'
    '                if entry in ("all", "both"):\n'
    '                    if getattr(self, "verbose", False):\n'
    '                        print(f"   🔬 [fix-78 diag] entry={entry} "\n'
    '                              f"meta_idle_streak(参数)={meta_idle_streak} "\n'
    '                              f"meta_idle_streak(view)={_mi_from_view} "\n'
    '                              f"effective={_mi_effective}")\n'
    '                    if _mi_effective >= 2:\n'
    '                        stop_reasons.append(\n'
    '                            f"ing 连续 {_mi_effective} 圈复述"\n'
    '                            f"（层内空转）")'
)

FIX_82_NEW = (
    '                _mi_from_view = getattr(view, "_meta_idle_streak", 0)\n'
    '                _mi_effective = max(meta_idle_streak, _mi_from_view)\n'
    '                if entry in ("all", "both"):\n'
    '                    if getattr(self, "verbose", False):\n'
    '                        print(f"   🔬 [fix-78 diag] entry={entry} "\n'
    '                              f"meta_idle_streak(参数)={meta_idle_streak} "\n'
    '                              f"meta_idle_streak(view)={_mi_from_view} "\n'
    '                              f"effective={_mi_effective} "\n'
    '                              f"soft_max={soft_max}")\n'
    '                    if _mi_effective >= 2:\n'
    '                        # v1.21.46 [fix-82] soft_max 之前不触发 fix-72 v4\n'
    '                        #   理由：soft_max 之前是"摊开/深入"阶段，尚未到\n'
    '                        #   自然安住检查点；fix-72 v4 抢跑会让对撞层/元层\n'
    '                        #   过早停止（v1.21.45 对撞层 2 圈停即为此）。\n'
    '                        if layer_no < soft_max:\n'
    '                            if getattr(self, "verbose", False):\n'
    '                                print(f"   ⏸ [fix-82] fix-72 v4 待触发"\n'
    '                                      f"（连续复述 {_mi_effective} 圈），"\n'
    '                                      f"但 layer_no={layer_no} < "\n'
    '                                      f"soft_max={soft_max}，先不停止")\n'
    '                        else:\n'
    '                            stop_reasons.append(\n'
    '                                f"ing 连续 {_mi_effective} 圈复述"\n'
    '                                f"（层内空转）")'
)


# ============================================================
# [fix-83] 对撞层 ing prompt 加硬约束
# ============================================================
FIX_83_OLD = (
    '        system = (\n'
    '            "你处于【ing · 对撞】。\\n"\n'
    '            f"对撞的对象是：{object_desc}\\n"'
)

FIX_83_NEW = (
    '        # v1.21.46 [fix-83] 对撞层 ing 硬约束：禁止逐句复述上游\n'
    '        #   理由：v1.21.45 对撞层 self_check 反复报 ing_rephrased=True，\n'
    '        #   可疑候选 13 条。ing 大量复述上游 view 的 manifest/collision。\n'
    '        #   修法：在 system prompt 里加一段对撞层专用硬约束。\n'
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
    '\n'
    '        system = (\n'
    '            "你处于【ing · 对撞】。\\n"\n'
    '            f"对撞的对象是：{object_desc}\\n"'
)

FIX_83_OLD2 = (
    '            f"【本层侧重】{self.phase.ing_focus}\\n"\n'
    '            "语气：清醒、克制，不煽情，不客服。\\n"\n'
    '            + ANTI_PRETTY\n'
    '            + self._self_block()\n'
    '        )\n'
    '        user = (\n'
    '            f"【原始问题/处境】\\n{anchor}\\n\\n"'
)

FIX_83_NEW2 = (
    '            f"【本层侧重】{self.phase.ing_focus}\\n"\n'
    '            "语气：清醒、克制，不煽情，不客服。\\n"\n'
    '            + _fix83_block\n'
    '            + ANTI_PRETTY\n'
    '            + self._self_block()\n'
    '        )\n'
    '        user = (\n'
    '            f"【原始问题/处境】\\n{anchor}\\n\\n"'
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
    ap = argparse.ArgumentParser(description="v1.21.45 → v1.21.46 patch")
    ap.add_argument("--src", required=True, help="源文件（v1.21.45）")
    ap.add_argument("--dst", required=True, help="目标文件（v1.21.46）")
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
        print("[X] 版本号替换失败，终止（确认源文件是 v1.21.45）")
        sys.exit(1)

    text, ok, msg = apply_patch(text, "doc-头版本号", DOC_VERSION_OLD,
                                 DOC_VERSION_NEW, args.force)
    print(f"  {msg}")
    # doc 头失败不终止，只是没加新历史段

    # ---- 三个 fix ----
    fixes = [
        ("fix-81 对撞层 min_rounds=3",
         FIX_81_OLD, FIX_81_NEW),
        ("fix-82 fix-72 v4 触发前检查 soft_max",
         FIX_82_OLD, FIX_82_NEW),
        ("fix-83a 对撞层 ing 硬约束 · 定义块",
         FIX_83_OLD, FIX_83_NEW),
        ("fix-83b 对撞层 ing 硬约束 · 注入 _fix83_block",
         FIX_83_OLD2, FIX_83_NEW2),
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
    print(f"  python {dst.name} --config dgtf_config.yaml "
          f"--rounds '0:2,1:3,both:4,all:4' 'P=NP'")


if __name__ == "__main__":
    main()