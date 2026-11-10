#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
patch_v1_21_47.py

把 v1.21.46 升级到 v1.21.47

本次三个补丁打包：

  [fix-84] 元层 ing 硬约束：扩展 fix-83 到 all 层
           理由：v1.21.46 对撞层已被 fix-83 救活（5 圈自然安住），
           但元层 ing 复述率仍偏高（8% → 13%）。元层 ing 是
           "整体 vs 局部对撞"，也容易复述上游 view。
           修法：把 fix-83 硬约束扩展到 all 层，措辞按元层改。

  [fix-85] 未深入方向统一守卫：覆盖所有停止路径
           理由：v1.21.46 里 uncovered 检查只挂在"自然安住"路径上，
           其他路径（fix-72 v4、无新 &、无线头、双通道收敛）不检查。
           v1.21.46 元层第 3 圈 fix-73 v4 检测到 15 条未深入方向，
           但 fix-72 v4 已先停，拦不住。
           修法：把 uncovered 检查挪到 stop_reasons 收集完成后，
           作为统一守卫。若未深入方向未消，推迟停止（最多 N 次）。
           原 fix-73 v4 在"自然安住"内的重复检查删除。

  [fix-86] 修行层探针加 covers 字段
           理由：fix-85 的未深入方向检查依赖 probes.covers，
           但修行层探针原本不带 covers（只有研究/对撞/元层有）。
           fix-85 若要在修行层生效，修行层探针必须先给出 covers。
           修法：修行层探针 prompt 加 covers 字段 + user 段加未触及项
           列表 + 解析段读 covers。

用法:
  python patch_v1_21_47.py --src 元DGTF-V1.21.46.py --dst 元DGTF-V1.21.47.py
  python patch_v1_21_47.py --src 元DGTF-V1.21.46.py --dst 元DGTF-V1.21.47.py --force
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


# ============================================================
# 版本头
# ============================================================
VERSION_OLD = '__version__ = "1.21.46"'
VERSION_NEW = '__version__ = "1.21.47"'

DOC_VERSION_OLD = '元 DGTF · v1.21.46'
DOC_VERSION_NEW = (
    '元 DGTF · v1.21.47\n'
    '\n'
    'v1.21.47 相对 v1.21.46 的改动（v1.21.46 全跑暴露问题修复）：\n'
    '\n'
    '  [fix-84] 元层 ing 硬约束：扩展 fix-83 到 all 层：\n'
    '           v1.21.46 对撞层已被 fix-83 救活（5 圈自然安住），\n'
    '           但元层 ing 复述率仍偏高（8% → 13%）。元层 ing 是\n'
    '           "整体 vs 局部对撞"，也容易复述上游 view。\n'
    '           修法：把 fix-83 硬约束扩展到 all 层，措辞按元层改。\n'
    '\n'
    '  [fix-85] 未深入方向统一守卫：覆盖所有停止路径：\n'
    '           v1.21.46 里 uncovered 检查只挂在"自然安住"路径上，\n'
    '           其他路径（fix-72 v4、无新 &、无线头、双通道收敛）不检查。\n'
    '           v1.21.46 元层第 3 圈 fix-73 v4 检测到 15 条未深入方向，\n'
    '           但 fix-72 v4 已先停，拦不住。\n'
    '           修法：把 uncovered 检查挪到 stop_reasons 收集完成后，\n'
    '           作为统一守卫。若未深入方向未消，推迟停止（最多 N 次）。\n'
    '           原 fix-73 v4 在"自然安住"内的重复检查删除。\n'
    '\n'
    '  [fix-86] 修行层探针加 covers 字段：\n'
    '           理由：fix-85 的未深入方向检查依赖 probes.covers，\n'
    '           但修行层探针原本不带 covers（只有研究/对撞/元层有）。\n'
    '           fix-85 若要在修行层生效，修行层探针必须先给出 covers。\n'
    '           修法：修行层探针 prompt 加 covers 字段 + user 段加未触及项\n'
    '           列表 + 解析段读 covers。'
)


# ============================================================
# [fix-84] 元层 ing 硬约束
# ============================================================
FIX_84_OLD = (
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

FIX_84_NEW = (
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


# ============================================================
# [fix-85] 未深入方向统一守卫
# ============================================================
# 第一部分：删除 fix-73 v4 在"自然安住"内的重复检查
FIX_85A_OLD = (
    '                    # v1.21.40 [fix-73 v2] 统一入口：\n'
    '                    #   任何自然安住理由触发前，先检查未深入方向。\n'
    '                    if _natural_rest_reason:\n'
    '                        _missed = self._check_uncovered_directions(view)\n'
    '                        if _missed:\n'
    '                            uncovered_streak += 1\n'
    '                            if uncovered_streak < 2:\n'
    '                                self.vp(\n'
    '                                    f"   ⚠️ [fix-73 v4] 自然安住待触发"\n'
    '                                    f"（{_natural_rest_reason}），"\n'
    '                                    f"但仍有 {len(_missed)} 条未深入方向"\n'
    '                                    f"（第 {uncovered_streak} 次），"\n'
    '                                    f"先不自然安住")\n'
    '                                for _m in _missed[:3]:\n'
    '                                    self.vp(f"      · {_m}")\n'
    '                                # 不追加 stop_reasons，不停\n'
    '                            else:\n'
    '                                self.vp(\n'
    '                                    f"   ⚠️ [fix-73 v4] 自然安住待触发"\n'
    '                                    f"（{_natural_rest_reason}），"\n'
    '                                    f"未深入方向连续 "\n'
    '                                    f"{uncovered_streak} 次未消，"\n'
    '                                    f"放行自然安住")\n'
    '                                stop_reasons.append(_natural_rest_reason)\n'
    '                        else:\n'
    '                            uncovered_streak = 0\n'
    '                            stop_reasons.append(_natural_rest_reason)\n'
    '                    if not stop_reasons and view.idle:'
)

FIX_85A_NEW = (
    '                    # v1.21.47 [fix-85] 自然安住理由直接入 stop_reasons；\n'
    '                    #   uncovered 检查已挪到统一守卫（覆盖所有停止路径）。\n'
    '                    if _natural_rest_reason:\n'
    '                        stop_reasons.append(_natural_rest_reason)\n'
    '                    if not stop_reasons and view.idle:'
)


# 第二部分：在 stop = "" 前插入统一守卫
FIX_85B_OLD = (
    '                stop = ""\n'
    '                if stop_reasons:\n'
    '                    stop = " + ".join(stop_reasons) + "，螺旋停止"\n'
    '\n'
    '                if entry == "both" and r == 0:'
)

FIX_85B_NEW = (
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
    '                        uncovered_streak = 0\n'
    '\n'
    '                stop = ""\n'
    '                if stop_reasons:\n'
    '                    stop = " + ".join(stop_reasons) + "，螺旋停止"\n'
    '\n'
    '                if entry == "both" and r == 0:'
)


# ============================================================
# [fix-86] 修行层探针加 covers（system prompt）
# ============================================================
FIX_86_SYS_OLD = (
    '            "3. 生成 1-3 个探针\\n"\n'
    '            "4. 每个探针必须给出 expected_gain（0.0-1.0）\\n"\n'
    '            "5. 每个探针必须给出 link\\n"\n'
    '            "6. 若确实推不动，probes 返回空数组\\n"\n'
    '            "7. engagements：**至少碰一个**。\\n"\n'
    '            "8. suspensions：把「看清了、可以碰、但决定不碰」的点写在这里。\\n"\n'
    '            "9. reconfirmations / revocations：对【上一层的悬置决定】的回应。\\n"\n'
    '            "严格 JSON：\\n"\n'
    '            \'{"probes":[{"question":"≤60字","link":"≤40字","expected_gain":0.6}],\'\n'
    '            \'"engagements":[{"target":"≤30字","how":"≤40字"}],\'\n'
    '            \'"suspensions":[{"target":"≤30字","reason":"≤40字",\'\n'
    '            \'"reason_type":"explicit|intuitive"}],\'\n'
    '            \'"reconfirmations":[{"suspension_id":"s_001","reason":"≤30字"}],\'\n'
    '            \'"revocations":[{"suspension_id":"s_002","reason":"≤40字"}]}\\n\''
)

FIX_86_SYS_NEW = (
    '            "3. 生成 1-3 个探针\\n"\n'
    '            "4. 每个探针必须给出 expected_gain（0.0-1.0）\\n"\n'
    '            "5. 每个探针必须给出 link\\n"\n'
    '            # v1.21.47 [fix-86] 修行层探针也加 covers 字段\n'
    '            "5b. 每条探针必须用 covers 声明它碰了下方【本层未触及项】"\n'
    '            "里的哪几项，\\n"\n'
    '            "   用编号引用（如 [\\"T1\\", \\"T3\\"]）。一条都没碰就填 []。\\n"\n'
    '            "   不要为了通过检查而乱填——covers 反映的是你这条探针的真实意图。\\n"\n'
    '            "6. 若确实推不动，probes 返回空数组\\n"\n'
    '            "7. engagements：**至少碰一个**。\\n"\n'
    '            "8. suspensions：把「看清了、可以碰、但决定不碰」的点写在这里。\\n"\n'
    '            "9. reconfirmations / revocations：对【上一层的悬置决定】的回应。\\n"\n'
    '            "严格 JSON：\\n"\n'
    '            \'{"probes":[{"question":"≤60字","link":"≤40字",\'\n'
    '            \'"expected_gain":0.6,"covers":["T1"]}],\'\n'
    '            \'"engagements":[{"target":"≤30字","how":"≤40字"}],\'\n'
    '            \'"suspensions":[{"target":"≤30字","reason":"≤40字",\'\n'
    '            \'"reason_type":"explicit|intuitive"}],\'\n'
    '            \'"reconfirmations":[{"suspension_id":"s_001","reason":"≤30字"}],\'\n'
    '            \'"revocations":[{"suspension_id":"s_002","reason":"≤40字"}]}\\n\''
)


# ============================================================
# [fix-86] 修行层探针加 covers（user 段 + 解析段 + 打印）
# ============================================================
FIX_86_USER_OLD = (
    '        if target_text:\n'
    '            user += f"\\n\\n【可以碰的点（按本层要求）】\\n{target_text}"\n'
    '        user += (\n'
    '            "\\n\\n【本层选择】\\n"\n'
    '            "你可以碰其中任意一个，也可以继续悬置，但要给出理由。\\n"\n'
    '            "至少碰一个（写进 engagements）。\\n"\n'
    '        )'
)

FIX_86_USER_NEW = (
    '        # v1.21.47 [fix-86] 修行层探针也列未触及项（供 covers 引用）\n'
    '        _fix86_untouched = [\n'
    '            str(u.get("desc", "")).strip()\n'
    '            for u in (view.untouched or [])\n'
    '            if str(u.get("desc", "")).strip()\n'
    '        ]\n'
    '        if _fix86_untouched:\n'
    '            _ut_lines = "\\n".join(\n'
    '                f"  T{i+1}. {d}"\n'
    '                for i, d in enumerate(_fix86_untouched))\n'
    '            user += ("\\n\\n【本层未触及项（covers 用编号引用）】\\n"\n'
    '                     + _ut_lines)\n'
    '        if target_text:\n'
    '            user += f"\\n\\n【可以碰的点（按本层要求）】\\n{target_text}"\n'
    '        user += (\n'
    '            "\\n\\n【本层选择】\\n"\n'
    '            "你可以碰其中任意一个，也可以继续悬置，但要给出理由。\\n"\n'
    '            "至少碰一个（写进 engagements）。\\n"\n'
    '        )'
)


# 解析段：读 covers
FIX_86_PARSE_OLD = (
    '            if not q or len(q) < 6 or not link:\n'
    '                continue\n'
    '            if gain < min_gain:\n'
    '                continue\n'
    '            out.append({"question": q, "link": link,\n'
    '                        "expected_gain": round(gain, 2)})\n'
    '\n'
    '        for e in (data.get("engagements") or []):\n'
    '            if not isinstance(e, dict):\n'
    '                continue\n'
    '            t = str(e.get("target", "")).strip()[:80]\n'
    '            if not t:\n'
    '                continue\n'
    '            view.engagements.append(\n'
    '                {"target": t, "how": str(e.get("how", "")).strip()[:160]})'
)

FIX_86_PARSE_NEW = (
    '            if not q or len(q) < 6 or not link:\n'
    '                continue\n'
    '            if gain < min_gain:\n'
    '                continue\n'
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
    '                        "covers": covers})\n'
    '\n'
    '        for e in (data.get("engagements") or []):\n'
    '            if not isinstance(e, dict):\n'
    '                continue\n'
    '            t = str(e.get("target", "")).strip()[:80]\n'
    '            if not t:\n'
    '                continue\n'
    '            view.engagements.append(\n'
    '                {"target": t, "how": str(e.get("how", "")).strip()[:160]})'
)


# 打印段
FIX_86_PRINT_OLD = (
    '        out.sort(key=lambda x: -x["expected_gain"])\n'
    '        out = out[:3]\n'
    '        for p in out:\n'
    '            self.vp(f"   🌱 {p[\'question\']}")\n'
    '            self.vp(f"      ↩ 回来：{p[\'link\']}｜增益{p[\'expected_gain\']}")\n'
    '        for e in view.engagements:'
)

FIX_86_PRINT_NEW = (
    '        out.sort(key=lambda x: -x["expected_gain"])\n'
    '        out = out[:3]\n'
    '        for p in out:\n'
    '            self.vp(f"   🌱 {p[\'question\']}")\n'
    '            self.vp(f"      ↩ 回来：{p[\'link\']}｜增益{p[\'expected_gain\']}")\n'
    '            if p.get("covers"):\n'
    '                self.vp(f"      ✓ covers={p[\'covers\']}")\n'
    '        for e in view.engagements:'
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
    ap = argparse.ArgumentParser(description="v1.21.46 → v1.21.47 patch")
    ap.add_argument("--src", required=True, help="源文件（v1.21.46）")
    ap.add_argument("--dst", required=True, help="目标文件（v1.21.47）")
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
        print("[X] 版本号替换失败，终止（确认源文件是 v1.21.46）")
        sys.exit(1)

    text, ok, msg = apply_patch(text, "doc-头版本号", DOC_VERSION_OLD,
                                 DOC_VERSION_NEW, args.force)
    print(f"  {msg}")

    # ---- 六个 fix 段 ----
    fixes = [
        ("fix-84 元层 ing 硬约束（扩展 fix-83 到 all）",
         FIX_84_OLD, FIX_84_NEW),
        ("fix-85a 删除 fix-73 v4 在自然安住内的重复检查",
         FIX_85A_OLD, FIX_85A_NEW),
        ("fix-85b 插入未深入方向统一守卫",
         FIX_85B_OLD, FIX_85B_NEW),
        ("fix-86a 修行层探针 system prompt 加 covers",
         FIX_86_SYS_OLD, FIX_86_SYS_NEW),
        ("fix-86b 修行层探针 user 段加未触及项",
         FIX_86_USER_OLD, FIX_86_USER_NEW),
        ("fix-86c 修行层探针解析段读 covers",
         FIX_86_PARSE_OLD, FIX_86_PARSE_NEW),
        ("fix-86d 修行层探针打印段加 covers",
         FIX_86_PRINT_OLD, FIX_86_PRINT_NEW),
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