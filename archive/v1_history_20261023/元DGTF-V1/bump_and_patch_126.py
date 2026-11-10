#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bump_and_patch_126.py — 生成元DGTF v1.21.26，不覆盖源文件。

用法：
  python bump_and_patch_126.py 元DGTF-V1.21.25.py

对应 v1.21.26 改动（研究层停止条件精确化，A+B+C）：
  fix-23 (方案 B) new_amps 判定改用 _overlap_coef >= 0.5
                  或 _similar >= new_thr 双判据
  fix-24 (方案 A) new_item_similarity 从 0.75 降到 0.55
  fix-25 (方案 C) 每 N 圈 LLM 检查结构饱和度：
                  若本圈新 & 未引入新维度，视为无新 &
"""

import re
import sys
import py_compile
from pathlib import Path


def bump_patch(ver: str) -> str:
    parts = ver.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError(f"不认识的版本号格式: {ver!r}（期望 X.Y.Z）")
    parts[2] = str(int(parts[2]) + 1)
    return ".".join(parts)


def new_filename(src: Path, old_ver: str, new_ver: str) -> Path:
    stem = src.stem
    if old_ver in stem:
        new_stem = stem.replace(old_ver, new_ver)
    else:
        new_stem = f"{stem}_v{new_ver}"
    return src.parent / f"{new_stem}{src.suffix}"


PATCHES = []


# ---------- fix-24 + fix-23 配置 ----------
PATCHES.append((
    "fix-23/24 配置加 new_item_overlap + 降 new_item_similarity",
    r'''        "new_item_similarity": 0.75,
        "round_window": 2,''',
    r'''        # v1.21.26 [fix-24, 方案 A] 从 0.75 降到 0.55：
        #   字面相似度阈值降低，让语义相近但措辞不同的句子更易判为重复
        "new_item_similarity": 0.55,
        # v1.21.26 [fix-23, 方案 B] _overlap_coef 阈值：
        #   overlap coefficient = |A∩B| / min(|A|,|B|)，
        #   对长短不均的句子更宽容，是 new_amps 判定的主判据
        "new_item_overlap": 0.5,
        # v1.21.26 [fix-25, 方案 C] 结构饱和度检查：
        #   每 structure_saturation_every_n 圈让 LLM 判断本圈新 &
        #   是否引入新的结构维度。若无新维度，本圈视为无新 &。
        "structure_saturation_enabled": True,
        "structure_saturation_every_n": 3,
        "round_window": 2,''',
))


# ---------- fix-23 new_amps/new_threads 双判据 ----------
PATCHES.append((
    "fix-23 new_amps/new_threads 判定改用双判据",
    r'''                new_amps = [d for d in added_amps
                            if not any(_similar(d, x, new_thr)
                                       for x in recent_amps)]
                new_threads = [d for d in added_threads
                               if not any(_similar(d, x, new_thr)
                                          for x in recent_threads)]''',
    r'''                # v1.21.26 [fix-23, 方案 B] 双判据：
                #   _overlap_coef（主）+ _similar（辅）任一命中即视为重复
                #   overlap 对长短不均的句子更敏感，能抓住语义重复
                overlap_thr = float(sp.get("new_item_overlap", 0.5))

                def _is_dup(d, x):
                    return (_overlap_coef(d, x) >= overlap_thr
                            or _similar(d, x, new_thr))

                new_amps = [d for d in added_amps
                            if not any(_is_dup(d, x) for x in recent_amps)]
                new_threads = [d for d in added_threads
                               if not any(_is_dup(d, x)
                                          for x in recent_threads)]''',
))


# ---------- fix-25a 新增 _check_structure_saturation 方法 ----------
PATCHES.append((
    "fix-25a MetaDGTF 加 _check_structure_saturation",
    r'''    def _assess_decidability(self, question: str) -> dict:
        """v1.21 [P0-1] 全局可判定性评估（调度器职责）。

        v1.21.25 保留为外部评估路径。默认模式下它与池评估并跑，
        结果由 _merge_decidability 合成。
        """
        d = DGTF("1", self.llm, self.config)
        d.verbose = False
        return d._assess_decidability(question)''',
    r'''    def _check_structure_saturation(
            self, new_amps: List[str],
            recent_amps: List[str]) -> Optional[bool]:
        """v1.21.26 [fix-25, 方案 C] 让 LLM 判断本圈新 & 是否引入了新维度。

        返回：
          True  = 引入了新结构维度（应重置 idle_new_amp）
          False = 只是换措辞复述（本圈应视为无新 &）
          None  = 判断失败（不改变 idle_new_amp）
        """
        if not new_amps:
            return None

        new_text = "\n".join(f"  N{i+1}. {d[:120]}"
                              for i, d in enumerate(new_amps[:8]))
        recent_text = "\n".join(f"  R{i+1}. {d[:120]}"
                                 for i, d in enumerate(recent_amps[:15])) \
            or "  （无）"

        system = (
            "你是【结构饱和度检查者】。\n"
            "\n"
            "本次运行的研究螺旋每圈会产出若干「& 印记」——\n"
            "撞不动、不可通约的结构。问题是：这些 & 会不会\n"
            "在若干圈后只是在换措辞重复同一个结构，而不产生新东西。\n"
            "\n"
            "【你的任务】\n"
            "判断本圈新增的 & 是否引入了**新的结构维度**。\n"
            "\n"
            "【判断标准】\n"
            "- 新维度 = 引入了之前没有的区分轴、新的关系类型、\n"
            "  新的对象类别。例如：从「执行链」跳到「责任链」，\n"
            "  从「记录位」跳到「写序位」，这是新维度。\n"
            "- 换措辞 = 同一结构轴上的重新表达、同义重命名、\n"
            "  细节展开、举例补充。例如：「认领者缺位」和\n"
            "  「写序分配者缺位」如果都在讲同一个空位，是同维度。\n"
            "\n"
            "【严格 JSON】\n"
            "{\n"
            '  "new_dimension": true|false,\n'
            '  "reason": "<=60字，说明判断理由",\n'
            '  "shared_axes": ["与新 & 重叠的已有结构轴，<=3条"]\n'
            "}\n"
        )
        user = (
            f"【本圈新 &（{len(new_amps)} 条）】\n{new_text}\n\n"
            f"【近几圈已有 &（{len(recent_amps)} 条）】\n{recent_text}"
        )

        try:
            raw = self.llm.call(system, user, 0.2, 500, json_mode=True)
        except Exception as e:
            logger.warning("结构饱和度检查失败: %s", e)
            return None

        data = self.llm.parse_json(raw) or {}
        nd = data.get("new_dimension")
        if isinstance(nd, bool):
            reason = str(data.get("reason", ""))[:200]
            self.vp(f"   🧭 结构饱和度判断："
                    f"{'有新维度' if nd else '无新维度'}（{reason}）")
            return nd
        return None

    def _assess_decidability(self, question: str) -> dict:
        """v1.21 [P0-1] 全局可判定性评估（调度器职责）。

        v1.21.25 保留为外部评估路径。默认模式下它与池评估并跑，
        结果由 _merge_decidability 合成。
        """
        d = DGTF("1", self.llm, self.config)
        d.verbose = False
        return d._assess_decidability(question)''',
))


# ---------- fix-25b run_layer 触发饱和度检查 ----------
PATCHES.append((
    "fix-25b run_layer 加结构饱和度检查触发",
    r'''                idle_new_amp = 0 if new_amps else idle_new_amp + 1
                idle_new_thread = 0 if new_threads else idle_new_thread + 1
                idle_stall = idle_stall + 1 if stalled else 0
                if rounds_n > 1:''',
    r'''                idle_new_amp = 0 if new_amps else idle_new_amp + 1
                idle_new_thread = 0 if new_threads else idle_new_thread + 1
                idle_stall = idle_stall + 1 if stalled else 0

                # v1.21.26 [fix-25, 方案 C] 结构饱和度检查：
                #   每 N 圈让 LLM 判断本圈新 & 是否引入新维度。
                #   若无新维度 → 视为无新 &，把 idle_new_amp 推到阈值。
                #   若有新维度 → 重置 idle_new_amp。
                #   失败（None）→ 保持原值。
                sat_enabled = bool(sp.get("structure_saturation_enabled", True))
                sat_every_n = int(sp.get("structure_saturation_every_n", 3))
                if (sat_enabled and sat_every_n > 0
                        and layer_no % sat_every_n == 0
                        and new_amps):
                    recent_for_sat = [x for lst in win_amps[-r_window:]
                                      for x in lst]
                    sat_verdict = self._check_structure_saturation(
                        new_amps, recent_for_sat)
                    if sat_verdict is False:
                        # 无新维度：把 idle_new_amp 推到阈值之上
                        idle_new_amp = max(idle_new_amp, r_idle_limit)
                        self.vp(f"      ↳ 无新维度，idle_new_amp 推到 "
                                f"{idle_new_amp}（视为无新 &）")
                    elif sat_verdict is True:
                        # 有新维度：重置
                        idle_new_amp = 0
                        self.vp(f"      ↳ 有新维度，idle_new_amp 重置为 0")

                if rounds_n > 1:''',
))


# ============================================================
# 版本号 + docstring 更新（修正版）
# ============================================================
def make_version_patches(old_ver: str, new_ver: str):
    patches = []

    # v1.21.25 的头部 docstring 第一段是：
    #   元 DGTF · v1.21.25
    #
    #   v1.21.25 相对 v1.21.24 的改动（双路评估 + 内部分解）：
    # 注意：历史版本号 v1.21.24 是硬编码的（记录上一版改了什么），
    #       不能用 old_ver 变量替换。
    old_header = (
        f'元 DGTF · v{old_ver}\n\n'
        f'v{old_ver} 相对 v1.21.24 的改动（双路评估 + 内部分解）：'
    )
    new_header = (
        f'元 DGTF · v{new_ver}\n\n'
        f'v{new_ver} 相对 v{old_ver} 的改动'
        f'（研究层停止条件精确化，A+B+C 三条一起）：\n'
        '\n'
        '  [fix-23, 方案 B] new_amps/new_threads 判定改用双判据：\n'
        '    _overlap_coef >= 0.5（主，语义相似）\n'
        '    或 _similar >= new_thr（辅，字面相似）\n'
        '    任一命中即视为重复。\n'
        '  [fix-24, 方案 A] new_item_similarity 从 0.75 降到 0.55。\n'
        '  [fix-25, 方案 C] 每 structure_saturation_every_n 圈让 LLM\n'
        '    判断本圈新 & 是否引入新的结构维度：\n'
        '    - 有新维度 → 重置 idle_new_amp\n'
        '    - 无新维度 → idle_new_amp 推到阈值（视为无新 &）\n'
        '    - 判断失败 → 保持原值\n'
        '\n'
        f'v{old_ver} 相对 v1.21.24 的改动（双路评估 + 内部分解）：'
    )
    patches.append(("版本号 docstring 头部更新", old_header, new_header))

    old_v = f'__version__ = "{old_ver}"'
    new_v = f'__version__ = "{new_ver}"'
    patches.append((f"__version__ {old_ver} → {new_ver}", old_v, new_v))

    return patches


# ============================================================
# 主流程
# ============================================================
def main():
    if len(sys.argv) < 2:
        print("用法: python bump_and_patch_126.py <源文件>")
        print("例如: python bump_and_patch_126.py 元DGTF-V1.21.25.py")
        sys.exit(1)

    src = Path(sys.argv[1])
    if not src.exists():
        print(f"✗ 源文件不存在: {src}")
        sys.exit(1)

    text = src.read_text(encoding="utf-8")

    m = re.search(r'^__version__\s*=\s*["\']([\d.]+)["\']',
                  text, re.MULTILINE)
    if not m:
        print("✗ 未找到 __version__ 定义")
        sys.exit(1)
    old_ver = m.group(1)
    new_ver = bump_patch(old_ver)
    print(f"源文件: {src}")
    print(f"版本:   {old_ver} → {new_ver}")

    dst = new_filename(src, old_ver, new_ver)
    if dst.exists():
        print(f"\n✗ 目标文件已存在: {dst}")
        print("   请删除或重命名后重试（不覆盖任何文件）")
        sys.exit(1)
    print(f"输出:   {dst}")
    print()

    all_patches = make_version_patches(old_ver, new_ver) + PATCHES

    failed = []
    for i, (name, old, new) in enumerate(all_patches, 1):
        n = text.count(old)
        if n == 0:
            failed.append((i, name, "未找到匹配"))
            print(f"✗ [{i:02d}] {name} — 未找到匹配")
            continue
        if n > 1:
            failed.append((i, name, f"匹配 {n} 次（预期 1 次）"))
            print(f"✗ [{i:02d}] {name} — 匹配 {n} 次（预期 1 次）")
            continue
        text = text.replace(old, new, 1)
        print(f"✓ [{i:02d}] {name}")

    if failed:
        print("\n" + "=" * 60)
        print("以下补丁块失败，未写出任何文件：")
        for i, name, reason in failed:
            print(f"  ✗ [{i:02d}] {name}: {reason}")
        print("=" * 60)
        print(f"\n请确认源文件是 元DGTF-V1.21.25 的原始未改动版本。")
        print("源文件保持原样，未做任何写入。")
        sys.exit(1)

    dst.write_text(text, encoding="utf-8")
    print(f"\n已写出新文件: {dst}")

    try:
        py_compile.compile(str(dst), doraise=True)
        print("✓ 语法校验通过")
    except py_compile.PyCompileError as e:
        dst.unlink()
        print(f"\n✗ 语法校验失败，已删除新文件：{e}")
        print("   源文件未受影响。")
        sys.exit(1)

    print("\n" + "=" * 60)
    print(f"✅ 完成：{src.name} → {dst.name}")
    print(f"   源文件未被修改")
    print("=" * 60)
    print("\n下一步：")
    print(f"  python {dst.name}")
    print("\n冒烟测试观察点（route=1, rounds=12）：")
    print("  · 研究层可能不再跑满 12 圈")
    print("  · 每 3 圈出现 '🧭 结构饱和度判断：有/无新维度'")
    print("  · 若连续判为无新维度，'连续无新增 &' 会涨")
    print("  · 停止理由可能变成：'连续 2 轮无新 & + 研究层双通道均收敛'")


if __name__ == "__main__":
    main()