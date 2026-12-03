# 前沿路线 · 第 164 轮：真实 SWE 20/20（pylint×4）

## 新实例 pylint-dev__pylint-7228

- base commit d597f252…
- 问题：非法正则选项直接抛 re.error/堆栈
  期望 argparse 清晰报错 + SystemExit
- 离线测试：function-rgx 非法时应见
  Error in provided regular expression
- before=False

## 依赖

升级 astroid 2.13.5（旧仓库 5859/6506 可能需回退 2.11.7）

## 修复

- pylint/config/argument.py
- 新增 _regexp_transformer 捕获 re.error
- 转 argparse.ArgumentTypeError
- 12 steps，132.4s，after=True，无回滚

## 汇总

- requests×6 + flask×3 + pytest×7 + pylint×4 = 20/20
- 跨 4 仓库
- swebench_real_lite：100%（CI 83.9–100）

## 环境

APP 2.16.542
warnings=[]
pending=0
余额 ¥7.85