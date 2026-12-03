# 前沿路线 · 第 161 轮：真实 SWE 18/18（pylint×2）

## 新实例 pylint-dev__pylint-6506

- base commit 0a4204fd…
- 问题：未知命令行选项抛自定义异常 + E0015
  期望走 argparse：stderr 输出 usage 与 Unrecognized option，抛 SystemExit
- 离线测试：Run([mod,"--unknown-option=yes"]) 应 SystemExit
- before=False

## 修复

- pylint/config/config_initialization.py
- 改用 linter._arg_parser.error(...)
- 13 steps，117.5s，after=True，无回滚

## 汇总

- requests×6 + flask×3 + pytest×7 + pylint×2 = 18/18
- 跨 4 仓库
- swebench_real_lite：100%（CI 82.4–100）

## 环境

APP 2.16.542
warnings=[]
pending=0
余额 ¥7.85