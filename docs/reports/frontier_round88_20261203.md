# 前沿路线 · 第 88 轮：真实 SWE-bench 13/13

## 新实例 pytest-dev__pytest-8906

- base commit 69356d20…
- 问题：模块级 pytest.skip(allow_module_level=False) 的错误信息过时
- 离线测试：子进程旧 pytest 跑模块级 skip，检查新提示
- before=False（旧文本）

## 修复

- _pytest/python.py _importtestmodule
- 更新 CollectError 文案，说明 allow_module_level=True
- 7 steps，48.4s，after=True，无回滚

## 汇总

- requests×6 + flask×3 + pytest×4 = 13/13
- swebench_real_lite：100%（CI 77.2–100）

## 环境

APP 2.16.494
warnings=[]
pending=0
余额 ¥24.10