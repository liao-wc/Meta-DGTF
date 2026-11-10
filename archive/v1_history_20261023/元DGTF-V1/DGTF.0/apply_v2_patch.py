#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DGTF v6.71-SP → v6.71-SP2 补丁
- trigger 改为 after_main_end：主系统任何停止都触发第二视角
- _append_cross_view_section 支持四种组合（双all/主all第二未/主未第二all/双未）
- _run_cross_view_check 传递 main_is_all，四种组合分别处理置信度
- run() 触发条件与打印分支相应更新

用法：
    python apply_v2_patch.py "DGTF v6.71 (SP).py"
"""
import re
import sys
import shutil
from pathlib import Path


# ============================================================
# 新方法代码
# ============================================================

NEW_APPEND_CROSS_VIEW = '''    def _append_cross_view_section(self, all_view: str,
                                     sp_result: Optional[dict],
                                     align_result: Optional[dict],
                                     conf_before: float,
                                     conf_after: float,
                                     main_is_all: bool = True) -> str:
        """在 all_view 末尾追加第四段：跨视角差异。

        四种组合：
          主 all + 第二 all   → 对齐判定
          主 all + 第二 未 all → 单视角收敛
          主 未 all + 第二 all → 第二视角收敛（主不翻转）
          主 未 all + 第二 未 all → 双视角均未收敛
        """
        if not sp_result:
            return all_view

        name = sp_result.get("perspective_name", "第二视角")
        sp_is_all = sp_result.get("is_all", False)

        lines = [all_view, ""]
        lines.append(f"## 四、跨视角差异（第二视角：{name}）")
        lines.append("")

        # 情况 A：双未收敛
        if not main_is_all and not sp_is_all:
            lines.append("- 对齐状态：**双视角均未收敛**")
            lines.append(f"- 第二视角安住原因："
                         f"{sp_result.get('stop_reason', '')}")
            lines.append(f"- 处理：两者都未达 all；all_view 仍按主视角产物生成，"
                         f"不因此降级，也不因此翻转")
            return "\\n".join(lines)

        # 情况 B：主 all，第二未 all
        if main_is_all and not sp_is_all:
            lines.append("- 对齐状态：**单视角收敛**（主视角 all，"
                         f"第二视角未达 all）")
            lines.append(f"- 第二视角安住原因："
                         f"{sp_result.get('stop_reason', '')}")
            lines.append(f"- 处理：主视角 all 成立，不因第二视角未达而降级")
            lines.append(f"- 置信度：{conf_before:.2f} → {conf_after:.2f}")
            return "\\n".join(lines)

        # 情况 C：主未 all，第二 all
        if not main_is_all and sp_is_all:
            lines.append("- 对齐状态：**第二视角收敛，主视角未达 all**")
            lines.append(f"- 第二视角安住原因："
                         f"{sp_result.get('stop_reason', '')}")
            lines.append(f"- 处理：主视角 all **不因此翻转**"
                         f"（第二视角无否决权），但此差异被记录")
            lines.append(f"- 置信度参考：{conf_before:.2f} → {conf_after:.2f}")
            lines.append("")
            lines.append("### 第二视角的回答")
            lines.append("")
            lines.append(sp_result.get("all_view", ""))
            return "\\n".join(lines)

        # 情况 D：双 all → 对齐判定
        if align_result is None:
            lines.append("- 对齐状态：未知（对齐判定失败）")
            return "\\n".join(lines)

        align = align_result.get("align", "unknown")
        align_label = {
            "same": "same（指向同一方向）",
            "subset": "subset（一个包含另一个）",
            "complementary": "complementary（互补）",
            "divergent": "divergent（分歧）",
            "orthogonal": "orthogonal（不可通约）",
            "unknown": "unknown",
        }.get(align, align)

        lines.append(f"- 对齐状态：{align_label}")
        if align_result.get("explain"):
            lines.append(f"- 判定说明：{align_result['explain']}")
        lines.append(f"- 置信度：{conf_before:.2f} → {conf_after:.2f}")
        lines.append(f"- 第二视角安住原因：{sp_result.get('stop_reason', '')}")

        shared = align_result.get("shared_points", [])
        if shared:
            lines.append("")
            lines.append("- **共同指向**：")
            for s in shared:
                lines.append(f"  - {s}")

        diffs = align_result.get("diff_points", [])
        if diffs:
            lines.append("")
            lines.append("- **差异点**（不消解，作为 & 或悬空线头保留）：")
            for d in diffs:
                lines.append(f"  - {d.get('point', '')}")
                lines.append(f"    - 主视角：{d.get('side_a', '')}")
                lines.append(f"    - 第二视角：{d.get('side_b', '')}")

        return "\\n".join(lines)
'''


NEW_RUN_CROSS_VIEW_CHECK = '''    def _run_cross_view_check(self, question: str, main_layers_data: List[dict],
                               main_all_view: str) -> dict:
        """总入口：跑第二视角 + 对齐判定 + 差异回流 + 追加第四段。"""
        main_layer_count = len(main_layers_data)
        last_check = main_layers_data[-1].get("all_check", {})
        conf_before = float(last_check.get("confidence", 0.0))
        main_is_all = bool(last_check.get("is_all", False))

        sp_result = self._run_second_perspective(question, main_layer_count)
        if not sp_result:
            return {
                "sp_result": None, "align": None,
                "conf_before": conf_before, "conf_after": conf_before,
                "new_all_view": main_all_view, "recycle_stats": {},
                "main_is_all": main_is_all,
            }

        align_result = None
        conf_after = conf_before
        recycle_stats = {}

        sp_is_all = bool(sp_result.get("is_all", False))

        if main_is_all and sp_is_all:
            align_result = self._align_views(
                question, main_all_view, sp_result["all_view"],
                name_a="主视角", name_b=sp_result["perspective_name"],
            )
            conf_after = self._adjust_confidence(
                conf_before, align_result.get("align", "unknown")
            )
        elif main_is_all and not sp_is_all:
            conf_after = conf_before * 0.95
        elif not main_is_all and sp_is_all:
            conf_after = min(1.0, conf_before + 0.1)
        else:
            conf_after = conf_before

        new_all_view = self._append_cross_view_section(
            main_all_view, sp_result, align_result,
            conf_before, conf_after,
            main_is_all=main_is_all,
        )

        return {
            "sp_result": sp_result,
            "align": align_result,
            "conf_before": conf_before,
            "conf_after": conf_after,
            "new_all_view": new_all_view,
            "recycle_stats": recycle_stats,
            "main_is_all": main_is_all,
        }
'''


# ============================================================
# run() 中的触发条件 + 打印分支
# ============================================================

OLD_TRIGGER = '''            # 7.1 第二视角系统
            last_check = layers_data[-1].get("all_check", {})
            sp_enabled = self.config.get(
                "second_perspective", {}).get("enabled", False)
            if sp_enabled and last_check.get("is_all"):'''

NEW_TRIGGER = '''            # 7.1 第二视角系统
            last_check = layers_data[-1].get("all_check", {})
            sp_cfg = self.config.get("second_perspective", {})
            sp_enabled = sp_cfg.get("enabled", False)
            sp_trigger = sp_cfg.get("trigger", "after_main_all")
            should_trigger = (
                sp_enabled
                and (sp_trigger == "after_main_end"
                     or last_check.get("is_all"))
            )
            if should_trigger:'''


OLD_PRINT_BRANCH = '''                        if align:
                            print(f"\\n🔭 [跨视角对齐] {align.get('align', '?')}")
                            if align.get("explain"):
                                print(f"   {align['explain']}")
                            print(f"   置信度：{conf_before:.2f} → "
                                  f"{conf_after:.2f}")

                            stats = self._recycle_cross_view_diff(
                                pool, align, len(layers_data)
                            )
                            cross_view_result["recycle_stats"] = stats
                            print(f"   差异回流：& 增 {stats['amp']} | "
                                  f"悬空线头增 {stats['threads']}")
                        else:
                            print(f"\\n🔭 [跨视角] 第二视角未判 all，"
                                  f"标注'单视角收敛'")

                        all_view = cross_view_result["new_all_view"]'''

NEW_PRINT_BRANCH = '''                        main_is_all_v = cross_view_result.get(
                            "main_is_all", False)
                        sp_is_all_v = sp.get("is_all", False)

                        if align:
                            print(f"\\n🔭 [跨视角对齐] {align.get('align', '?')}")
                            if align.get("explain"):
                                print(f"   {align['explain']}")
                            print(f"   置信度：{conf_before:.2f} → "
                                  f"{conf_after:.2f}")

                            stats = self._recycle_cross_view_diff(
                                pool, align, len(layers_data)
                            )
                            cross_view_result["recycle_stats"] = stats
                            print(f"   差异回流：& 增 {stats['amp']} | "
                                  f"悬空线头增 {stats['threads']}")
                        elif main_is_all_v and not sp_is_all_v:
                            print(f"\\n🔭 [跨视角] 第二视角未判 all，"
                                  f"标注'单视角收敛'")
                        elif not main_is_all_v and sp_is_all_v:
                            print(f"\\n🔭 [跨视角] 第二视角已收敛，"
                                  f"主视角未达 all（不翻转主视角结果）")
                        else:
                            print(f"\\n🔭 [跨视角] 双视角均未收敛")

                        all_view = cross_view_result["new_all_view"]'''


# ============================================================
# 补丁应用逻辑
# ============================================================

def replace_class_method(text: str, name: str, new_code: str) -> str:
    """替换类方法：从 '    def name(' 到下一个同级方法、装饰器或顶层定义。

    关键修复：前瞻包含 @ 和空行，避免吞掉紧随其后的 @staticmethod。
    """
    pat = re.compile(
        rf"^    def {re.escape(name)}\(.*?(?=^    @|^    def |^def |^\n\nif |^\n\nclass |\Z)",
        re.DOTALL | re.MULTILINE,
    )
    m = pat.search(text)
    if not m:
        raise RuntimeError(f"找不到方法：{name}")
    return text[:m.start()] + new_code + text[m.end():]


def main():
    if len(sys.argv) < 2:
        print("用法：python apply_v2_patch.py <SP版本文件路径>")
        print('例如：python apply_v2_patch.py "DGTF v6.71 (SP).py"')
        sys.exit(1)

    src = Path(sys.argv[1])
    if not src.exists():
        print(f"❌ 文件不存在：{src}")
        sys.exit(1)

    bak = src.with_name(src.stem + src.suffix + ".bak2")
    shutil.copy2(src, bak)
    print(f"✓ 已备份：{bak}")

    try:
        text = src.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = src.read_text(encoding="gbk")
        print("  （使用 GBK 编码读取）")

    # 1. trigger 改为 after_main_end
    old_trigger_cfg = '"trigger": "after_main_all",'
    new_trigger_cfg = '"trigger": "after_main_end",'
    if old_trigger_cfg in text:
        text = text.replace(old_trigger_cfg, new_trigger_cfg)
        print("  ✓ 配置 trigger → after_main_end")
    else:
        print("  ○ 配置 trigger 已是新值或未找到，跳过")

    # 2. 替换 _append_cross_view_section
    try:
        text = replace_class_method(
            text, "_append_cross_view_section", NEW_APPEND_CROSS_VIEW)
        print("  ✓ 替换 _append_cross_view_section（四种组合）")
    except Exception as e:
        print(f"  ✗ 替换 _append_cross_view_section 失败：{e}")
        sys.exit(2)

    # 3. 替换 _run_cross_view_check
    try:
        text = replace_class_method(
            text, "_run_cross_view_check", NEW_RUN_CROSS_VIEW_CHECK)
        print("  ✓ 替换 _run_cross_view_check（传递 main_is_all）")
    except Exception as e:
        print(f"  ✗ 替换 _run_cross_view_check 失败：{e}")
        sys.exit(2)

    # 4. 触发条件替换
    if OLD_TRIGGER in text:
        text = text.replace(OLD_TRIGGER, NEW_TRIGGER)
        print("  ✓ run() 触发条件（after_main_end 或 is_all）")
    else:
        print("  ⚠️ run() 触发条件未找到匹配，可能已被手动改过")
        print("     请检查 run() 里 '# 7.1 第二视角系统' 附近")

    # 5. 打印分支替换
    if OLD_PRINT_BRANCH in text:
        text = text.replace(OLD_PRINT_BRANCH, NEW_PRINT_BRANCH)
        print("  ✓ run() 打印分支（四种组合）")
    else:
        print("  ⚠️ run() 打印分支未找到匹配，可能已被手动改过")

    # 写出
    dst = src.with_name(src.stem.replace(" (SP)", "") + " (SP2)" + src.suffix)
    if dst == src:
        dst = src.with_name(src.stem + " (SP2)" + src.suffix)
    dst.write_text(text, encoding="utf-8")
    print(f"\n✓ 已生成：{dst}")
    print(f"✓ 原文件备份：{bak}")


if __name__ == "__main__":
    main()