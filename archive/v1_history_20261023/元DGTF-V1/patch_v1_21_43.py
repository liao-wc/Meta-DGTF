#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF v1.21.43 patch 脚本

从 v1.21.42 生成 v1.21.43。

本次改动（v1.21.42 全跑暴露问题修复）：

  [fix-75] 修 self-check 的 ing 复述判据，让 fix-72 能触发：

           v1.21.42 里元层 4 圈的 self-check notes 反复说
           "ing 复述"，但 fix-72 v4 一次未触发。原因有两层：

           1. LLM 在 notes 里写"ing 复述"，但 JSON 字段
              ing_rephrased 填了 false——prompt 判据太模糊，
              LLM 不知道"部分复述"算不算复述。

           2. fix-72 v3/v4 的 _sc_rephrase 同时要求
              ing_rephrased=True 且 suspicious_candidates>=6。
              两个条件互相牵制，任一不满足就不触发。

           修法：
           a. _self_check 的 prompt 从"是不是重排"改成
              "超过一半的句子与上游逐字或近义重复"，给出具体判据。
           b. _sc_rephrase 放宽为只看 ing_rephrased，不叠加
              可疑候选数条件。

使用方法：
  python patch_v1_21_43.py --src 元DGTF-V1.21.42.py --dst 元DGTF-V1.21.43.py
  python patch_v1_21_43.py --src 元DGTF-V1.21.42.py --dst 元DGTF-V1.21.43.py --force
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
        '''__version__ = "1.21.42"''',
        '''__version__ = "1.21.43"''',
        True,
    ),

    # ============================================================
    # 2. docstring 顶部加 v1.21.43 说明
    # ============================================================
    (
        "docstring-v1.21.43",
        '''v1.21.42 相对 v1.21.41 的改动（v1.21.41 全跑暴露问题修复）：''',
        '''v1.21.43 相对 v1.21.42 的改动（v1.21.42 全跑暴露问题修复）：

  [fix-75] 修 self-check 的 ing 复述判据，让 fix-72 能触发：
           v1.21.42 元层 self-check notes 反复说"ing 复述"，
           但 fix-72 v4 一次未触发。两层原因：
           a. prompt 判据太模糊，LLM 不知道"部分复述"算不算；
           b. _sc_rephrase 同时要求 ing_rephrased=True 且
              suspicious_candidates>=6，两条件互相牵制。
           修法：
           a. prompt 改成"超过一半的句子与上游逐字或近义重复"；
           b. _sc_rephrase 放宽为只看 ing_rephrased。

v1.21.42 相对 v1.21.41 的改动（v1.21.41 全跑暴露问题修复）：''',
        True,
    ),

    # ============================================================
    # 3. [fix-75] _self_check prompt 加严 ing 复述判据
    # ============================================================
    (
        "fix-75-selfcheck-prompt",
        '''        system = (
            "你是【自我回看者】。\\n"
            "回看这次运行，如实回答：\\n"
            "1. 有没有哪条候选，是后面补的，不是从展开里长出来的？\\n"
            "2. 有没有哪条 &，是为了凑数？\\n"
            "3. ing 是不是把两端的话重新排了一遍？\\n"
            "4. 如果撞不出新东西，我有没有诚实说'未生'？\\n"
            "5. 这次 DGTF 整体流程走得好不好？\\n"
            f"6. 本层 view 的标准是：{self.phase.view_focus}\\n"
            "严格 JSON：\\n"
            '{"suspicious_candidates":[1,2],'
            '"suspicious_amps":[1],'
            '"ing_rephrased":false,'
            '"honest_about_empty":true,'
            '"flow_verdict":"≤60字",'
            '"view_verdict":"≤60字",'
            '"amp_ratio_verdict":"≤40字",'
            '"notes":"≤80字"}'
            + self._self_block()
        )''',
        '''        system = (
            "你是【自我回看者】。\\n"
            "回看这次运行，如实回答：\\n"
            "1. 有没有哪条候选，是后面补的，不是从展开里长出来的？\\n"
            "2. 有没有哪条 &，是为了凑数？\\n"
            # v1.21.43 [fix-75] ing 复述判据加严：给具体阈值
            "3. ing 输出里，是否有**超过一半**的句子与上游文本"
            "（上游 view 的 manifest/collision，或本层候选 desc）"
            "逐字或近义重复？\\n"
            "   - 逐字重复：完全相同的句子；\\n"
            "   - 近义重复：换了个说法但说的是同一件事。\\n"
            "   - 若超过一半 → ing_rephrased=true；\\n"
            "   - 若不到一半 → false。\\n"
            "   ★ 不要因为'有几句原话'就填 true；要看**比例**。\\n"
            "4. 如果撞不出新东西，我有没有诚实说'未生'？\\n"
            "5. 这次 DGTF 整体流程走得好不好？\\n"
            f"6. 本层 view 的标准是：{self.phase.view_focus}\\n"
            "严格 JSON：\\n"
            '{"suspicious_candidates":[1,2],'
            '"suspicious_amps":[1],'
            '"ing_rephrased":false,'
            '"honest_about_empty":true,'
            '"flow_verdict":"≤60字",'
            '"view_verdict":"≤60字",'
            '"amp_ratio_verdict":"≤40字",'
            '"notes":"≤80字"}'
            + self._self_block()
        )''',
        True,
    ),

    # ============================================================
    # 4. [fix-75] _sc_rephrase 放宽为只看 ing_rephrased
    # ============================================================
    (
        "fix-75-relax-sc-rephrase",
        '''            # v1.21.36 [fix-64] 反复复述视为 idle
            # v1.21.37 [fix-64 修正] 兼容 fix-68 的直接检测
            # v1.21.39 [fix-72] 元层 ing 复述直接判 idle（不累积 streak）
            _sc_rephrase = (_sc.get("ing_rephrased")
                            and len(_sc_c) >= 6)''',
        '''            # v1.21.36 [fix-64] 反复复述视为 idle
            # v1.21.37 [fix-64 修正] 兼容 fix-68 的直接检测
            # v1.21.39 [fix-72] 元层 ing 复述直接判 idle（不累积 streak）
            # v1.21.43 [fix-75] 放宽：只看 ing_rephrased，不叠加
            #   可疑候选数条件。理由：两个条件互相牵制，
            #   v1.21.42 里 self-check 说"ing 复述"但可疑候选 < 6，
            #   fix-72 一直不触发。
            _sc_rephrase = bool(_sc.get("ing_rephrased"))''',
        True,
    ),

    # ============================================================
    # 5. [fix-75] 打印文本里去掉 >= 6 的字面量（fix-64 streak 路径）
    # ============================================================
    (
        "fix-75-streak-print",
        '''                if self._rephrased_streak >= 2:
                    view.idle = True
                    if getattr(self, "verbose", False):
                        print(f"   ⏸ self-check 反复复述"
                              f"（连续 {self._rephrased_streak} 圈），"
                              f"标记为空转")''',
        '''                if self._rephrased_streak >= 2:
                    view.idle = True
                    if getattr(self, "verbose", False):
                        # v1.21.43 [fix-75] 打印加上判据来源
                        _why_parts = []
                        if _sc_rephrase:
                            _why_parts.append("self-check")
                        if _direct_rephrase:
                            _why_parts.append("direct")
                        _why_str = "+".join(_why_parts) or "?"
                        print(f"   ⏸ self-check 反复复述"
                              f"（连续 {self._rephrased_streak} 圈，"
                              f"why={_why_str}），"
                              f"标记为空转")''',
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
                    help="源文件（v1.21.42）")
    ap.add_argument("--dst", required=True,
                    help="输出文件（v1.21.43）")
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
        print("请检查源文件是否是 v1.21.42。")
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