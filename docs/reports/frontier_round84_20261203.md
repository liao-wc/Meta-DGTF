# 前沿路线 · 第 84 轮：真实 SWE-bench 10/10（第三仓库 pytest）

## 新实例 pytest-dev__pytest-11143

- pytest base commit 6995257c…
- 问题：模块首表达式是整数 0 时，断言重写误当 docstring
  → TypeError: argument of type 'int' is not iterable
- 离线测试：用旧 pytest 跑首行 0 的模块，期望 rc=0 且 1 passed
- before=False（TypeError）

## 修复

- _pytest/assertion/rewrite.py
- docstring 判定增加 isinstance(item.value.value, str)
- 8 steps，61.2s，after=True，无回滚

## 汇总

- requests×6 + flask×3 + pytest×1 = 10/10
- swebench_real_lite：100%（CI 72.2–100）
- 跨 3 个仓库

## 环境

APP 2.16.494
warnings=[]
pending=0
余额 ¥25.70