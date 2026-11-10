#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DGTF SP2 修复：确保第二视角系统在主系统任何停止后都触发。
强制修正两处：
  1. DEFAULT_CONFIG 里 trigger → after_main_end
  2. run() 里触发条件 → should_trigger 逻辑

用法：
    python fix_v3.py "DGTF v6.71 (SP2).py"
"""
import re
import sys
import shutil
from pathlib import Path


def main():
    if len(sys.argv) < 2:
        print("用法：python fix_v3.py <SP2版本文件路径>")
        print('例如：python fix_v3.py "DGTF v6.71 (SP2).py"')
        sys.exit(1)

    f = Path(sys.argv[1])
    if not f.exists():
        print(f"❌ 文件不存在：{f}")
        sys.exit(1)

    bak = f.with_name(f.stem + f.suffix + ".bak3")
    shutil.copy2(f, bak)
    print(f"✓ 已备份：{bak}")

    try:
        text = f.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = f.read_text(encoding="gbk")
        print("  （使用 GBK 编码读取）")

    changes = 0

    # ---- 1. 修 DEFAULT_CONFIG 里的 trigger ----
    if '"trigger": "after_main_all"' in text:
        text = text.replace(
            '"trigger": "after_main_all"',
            '"trigger": "after_main_end"',
            1,  # 只替换第一次出现（config 里的那处）
        )
        print("  ✓ DEFAULT_CONFIG trigger → after_main_end")
        changes += 1
    elif '"trigger": "after_main_end"' in text:
        print("  ○ DEFAULT_CONFIG trigger 已是 after_main_end")
    else:
        print("  ⚠️ 未找到 trigger 配置字段，可能 config 已分离")

    # ---- 2. 修 run() 里的触发条件 ----
    # 用宽松正则：找到 "# 7.1 第二视角系统" 之后的旧触发逻辑
    old_pattern = re.compile(
        r"(# 7\.1 第二视角系统\s*\n"
        r"            last_check = layers_data\[-1\]\.get\(\"all_check\", \{\}\)\s*\n"
        r"            sp_enabled = self\.config\.get\(\s*\n"
        r"                \"second_perspective\", \{\}\)\.get\(\"enabled\", False\)\s*\n"
        r"            if sp_enabled and last_check\.get\(\"is_all\"\):)",
    )

    new_code = '''# 7.1 第二视角系统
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

    if old_pattern.search(text):
        text = old_pattern.sub(new_code, text, count=1)
        print("  ✓ run() 触发条件（旧版本 → 新版本）")
        changes += 1
    elif "should_trigger" in text:
        print("  ○ run() 触发条件已是新版本（含 should_trigger）")
    else:
        # 尝试更暴力的替换：直接找 "if sp_enabled and last_check.get(\"is_all\"):"
        old_alt = 'if sp_enabled and last_check.get("is_all"):'
        if old_alt in text:
            # 找到包含它的整段
            idx = text.find(old_alt)
            # 往前找 "# 7.1 第二视角系统"
            start = text.rfind("# 7.1 第二视角系统", 0, idx)
            if start > 0:
                # 往后找 "if should_trigger:" 的替代点
                text = text[:start] + new_code + text[idx + len(old_alt):]
                print("  ✓ run() 触发条件（暴力替换）")
                changes += 1
            else:
                print("  ✗ 找到旧条件但找不到锚点，请手动检查")
                sys.exit(2)
        else:
            print("  ✗ 无法定位 run() 触发条件")
            print("     请搜索：'# 7.1 第二视角系统'")
            sys.exit(2)

    # ---- 3. 检查用户 config.yaml（可选） ----
    cfg_yaml = f.parent / "dgtf_config.yaml"
    if cfg_yaml.exists():
        try:
            ytext = cfg_yaml.read_text(encoding="utf-8")
            if '"trigger": "after_main_all"' in ytext:
                ytext = ytext.replace(
                    '"trigger": "after_main_all"',
                    '"trigger": "after_main_end"',
                )
                cfg_bak = cfg_yaml.with_suffix(".yaml.bak")
                shutil.copy2(cfg_yaml, cfg_bak)
                cfg_yaml.write_text(ytext, encoding="utf-8")
                print(f"  ✓ 用户 config.yaml trigger 已修正（备份：{cfg_bak}）")
                changes += 1
            elif "trigger" in ytext and "after_main_end" in ytext:
                print("  ○ 用户 config.yaml trigger 已是新值")
            elif "second_perspective" in ytext:
                print("  ⚠️ config.yaml 里有 second_perspective 但未见 trigger，"
                      "请手动检查")
        except Exception as e:
            print(f"  ⚠️ 检查 config.yaml 时出错：{e}")

    # ---- 写出 ----
    if changes == 0:
        print("\n○ 无需修改（可能已全部正确）")
        return

    f.write_text(text, encoding="utf-8")
    print(f"\n✓ 共修改 {changes} 处，已保存：{f}")
    print(f"✓ 备份：{bak}")


if __name__ == "__main__":
    main()