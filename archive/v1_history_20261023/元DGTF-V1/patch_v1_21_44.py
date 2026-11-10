#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
元 DGTF v1.21.44 patch 脚本（修复版）

从 v1.21.43 生成 v1.21.44。

本次改动：
  [fix-76] rephrased_streak / meta_idle_streak 改成层内局部变量：
           把长的 fix-76-apply-use-local 拆成 7 个短子 patch，
           每个只替换 1-2 行，避免长 old 串匹配失败。
           同时删除 __init__ 修改（无必要——保留旧实例属性无害）。
  [fix-77] _cross_round_dedup 更严格去重。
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
        '''__version__ = "1.21.43"''',
        '''__version__ = "1.21.44"''',
        True,
    ),

    # ============================================================
    # 2. docstring
    # ============================================================
    (
        "docstring-v1.21.44",
        '''v1.21.43 相对 v1.21.42 的改动（v1.21.42 全跑暴露问题修复）：''',
        '''v1.21.44 相对 v1.21.43 的改动（v1.21.43 全跑暴露问题修复）：

  [fix-76] rephrased_streak / meta_idle_streak 改成层内局部变量：
           v1.21.43 里修行层跑 10 圈，结束时 self._rephrased_streak=3；
           研究层第 1 圈直接显示 streak=4（跨层污染）。
           v1.21.42 只重置了 self._meta_idle_streak，漏了
           self._rephrased_streak。
  [fix-77] _cross_round_dedup 更严格去重：
           overlap_thr 0.70→0.65，sim_thr 0.75→0.70；
           max_n candidates 80→60、amps 30→25、threads 20→15。

v1.21.43 相对 v1.21.42 的改动（v1.21.42 全跑暴露问题修复）：''',
        True,
    ),

    # ============================================================
    # 3. [fix-76] run_layer 入口：加两个局部变量
    # ============================================================
    (
        "fix-76-run-layer-init",
        '''        def run_layer(entry: str, make_inp, n_rounds: int = 0) -> View:
            # v1.21.42 [fix-73 v4] 改用层内局部变量，彻底避免跨层污染
            #   v1.21.41 用 self._uncovered_streak 在入口重置，
            #   但元层第 3 圈仍显示"连续 3 次"（重置未生效或另有累加）。
            #   改用局部变量 uncovered_streak，天然隔离，不依赖重置。
            uncovered_streak = 0
            # v1.21.42 [fix-72 v4] 每层重置连续复述计数
            self._meta_idle_streak = 0
            sp = _spiral_for(self.config, entry)''',
        '''        def run_layer(entry: str, make_inp, n_rounds: int = 0) -> View:
            # v1.21.42 [fix-73 v4] 改用层内局部变量，彻底避免跨层污染
            uncovered_streak = 0
            # v1.21.44 [fix-76] rephrased_streak / meta_idle_streak
            #   也改成局部变量。v1.21.43 暴露：修行层跑 10 圈后
            #   self._rephrased_streak=3，研究层第 1 圈直接显示 4。
            rephrased_streak = 0
            meta_idle_streak = 0
            sp = _spiral_for(self.config, entry)''',
        True,
    ),

    # ============================================================
    # 4. [fix-76] _apply_view_to_pool 签名
    # ============================================================
    (
        "fix-76-apply-signature",
        '''    def _apply_view_to_pool(self, view: View, pool: Pool, entry: str) -> None:''',
        '''    def _apply_view_to_pool(self, view: View, pool: Pool, entry: str,
                            rephrased_streak: int = 0,
                            meta_idle_streak: int = 0):''',
        True,
    ),

    # ============================================================
    # 5. [fix-76] 子 patch A：if 分支里的 self._rephrased_streak = 0
    # ============================================================
    (
        "fix-76-use-local-A",
        '''                view.idle = True
                self._rephrased_streak = 0
                # v1.21.42 [fix-72 v4] 单独累积连续复述''',
        '''                view.idle = True
                rephrased_streak = 0
                # v1.21.42 [fix-72 v4] 单独累积连续复述''',
        True,
    ),

    # ============================================================
    # 6. [fix-76] 子 patch B：累积 _meta_idle_streak
    # ============================================================
    (
        "fix-76-use-local-B",
        '''                self._meta_idle_streak = (
                    getattr(self, "_meta_idle_streak", 0) + 1)''',
        '''                meta_idle_streak += 1''',
        True,
    ),

    # ============================================================
    # 7. [fix-76] 子 patch C：print 里的 self._meta_idle_streak
    # ============================================================
    (
        "fix-76-use-local-C",
        '''                          f"（连续 {self._meta_idle_streak} 圈）")''',
        '''                          f"（连续 {meta_idle_streak} 圈）")''',
        True,
    ),

    # ============================================================
    # 8. [fix-76] 子 patch D：elif 分支里 self._meta_idle_streak = 0
    # ============================================================
    (
        "fix-76-use-local-D",
        '''            elif _is_meta_or_duel:
                # v1.21.42 [fix-72 v4] 未复述时重置连续计数
                self._meta_idle_streak = 0''',
        '''            elif _is_meta_or_duel:
                # v1.21.42 [fix-72 v4] 未复述时重置连续计数
                meta_idle_streak = 0''',
        True,
    ),

    # ============================================================
    # 9. [fix-76] 子 patch E：else 分支里 self._rephrased_streak 累积
    # ============================================================
    (
        "fix-76-use-local-E",
        '''                if _sc_rephrase or _direct_rephrase:
                    self._rephrased_streak += 1
                else:
                    self._rephrased_streak = 0''',
        '''                if _sc_rephrase or _direct_rephrase:
                    rephrased_streak += 1
                else:
                    rephrased_streak = 0''',
        True,
    ),

    # ============================================================
    # 10. [fix-76] 子 patch F：print 里的 self._rephrased_streak
    # ============================================================
    (
        "fix-76-use-local-F",
        '''                    print(f"   🔬 rephrase streak={self._rephrased_streak}"''',
        '''                    print(f"   🔬 rephrase streak={rephrased_streak}"''',
        True,
    ),

    # ============================================================
    # 11. [fix-76] 子 patch G：if self._rephrased_streak >= 2
    # ============================================================
    (
        "fix-76-use-local-G",
        '''                if self._rephrased_streak >= 2:
                    view.idle = True''',
        '''                if rephrased_streak >= 2:
                    view.idle = True''',
        True,
    ),

    # ============================================================
    # 12. [fix-76] 子 patch H：print 里的 self._rephrased_streak 圈数
    # ============================================================
    (
        "fix-76-use-local-H",
        '''                              f"（连续 {self._rephrased_streak} 圈，"''',
        '''                              f"（连续 {rephrased_streak} 圈，"''',
        True,
    ),

    # ============================================================
    # 13. [fix-76] _apply_view_to_pool 末尾加 return
    # ============================================================
    (
        "fix-76-apply-return",
        '''            pool.add_undecidable(view.undecidable_product,
                                 und_aspects=und_aspects)''',
        '''            pool.add_undecidable(view.undecidable_product,
                                 und_aspects=und_aspects)
        # v1.21.44 [fix-76] 返回两个 streak（局部变量）
        return rephrased_streak, meta_idle_streak''',
        True,
    ),

    # ============================================================
    # 14. [fix-76] run_layer 里调用处接收返回值
    # ============================================================
    (
        "fix-76-apply-call",
        '''                # v1.21.29 [重构] 调度器执行状态更新
                self._apply_view_to_pool(view, pool, entry)''',
        '''                # v1.21.29 [重构] 调度器执行状态更新
                # v1.21.44 [fix-76] 接收回传的 streak（局部变量）
                rephrased_streak, meta_idle_streak = (
                    self._apply_view_to_pool(
                        view, pool, entry,
                        rephrased_streak, meta_idle_streak))''',
        True,
    ),

    # ============================================================
    # 15. [fix-76] 停止检查读局部变量 meta_idle_streak
    # ============================================================
    (
        "fix-76-stop-check",
        '''                if (entry in ("all", "both")
                        and getattr(self, "_meta_idle_streak", 0) >= 2):
                    stop_reasons.append(
                        f"ing 连续 {self._meta_idle_streak} 圈复述"
                        f"（层内空转）")''',
        '''                if (entry in ("all", "both")
                        and meta_idle_streak >= 2):
                    stop_reasons.append(
                        f"ing 连续 {meta_idle_streak} 圈复述"
                        f"（层内空转）")''',
        True,
    ),

    # ============================================================
    # 16. [fix-77] _cross_round_dedup 更严格去重
    # ============================================================
    (
        "fix-77-stricter-dedup",
        '''                view.candidates = _cross_round_dedup(
                    view.candidates or [],
                    overlap_thr=0.70, sim_thr=0.75, max_n=80)
                view.amps = _cross_round_dedup(
                    view.amps or [],
                    overlap_thr=0.70, sim_thr=0.75, max_n=30)
                view.threads = _cross_round_dedup(
                    view.threads or [],
                    overlap_thr=0.70, sim_thr=0.75, max_n=20)''',
        '''                # v1.21.44 [fix-77] 更严格去重：
                #   overlap_thr 0.70→0.65，sim_thr 0.75→0.70；
                #   max_n candidates 80→60、amps 30→25、threads 20→15。
                view.candidates = _cross_round_dedup(
                    view.candidates or [],
                    overlap_thr=0.65, sim_thr=0.70, max_n=60)
                view.amps = _cross_round_dedup(
                    view.amps or [],
                    overlap_thr=0.65, sim_thr=0.70, max_n=25)
                view.threads = _cross_round_dedup(
                    view.threads or [],
                    overlap_thr=0.65, sim_thr=0.70, max_n=15)''',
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
                # 打印 old 串的前 80 字符，方便排查
                snippet = old.replace("\n", "⏎")[:80]
                failed.append((name, f"old 串未找到 | 开头：{snippet!r}"))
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
                    help="源文件（v1.21.43）")
    ap.add_argument("--dst", required=True,
                    help="输出文件（v1.21.44）")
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
        print("请把上面每一条失败项的「开头」片段拿到源文件里 grep，")
        print("看看实际代码里的字符/缩进是否一致。")
        print("如果某一行确实不存在（例如 __init__ 里的属性），")
        print("可以把对应 patch 项的 required 改成 False，或直接删掉该行。")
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