# 前沿路线 · 第 163 轮：真实 SWE 19/19（pylint×3）

## 新实例 pylint-dev__pylint-7080

- base commit 3c5eca2d…
- 问题：_is_ignored_file 用原始 element 匹配路径正则
  "./tests/..." 无法命中忽略规则（#6964）
- 离线测试：./tests/functional/i.py 应返回 True
- before=False

## 修复

- pylint/lint/expand_modules.py
- element = os.path.normpath(element) 先归一化
- 5 steps，106.6s，after=True，无回滚

## 汇总

- requests×6 + flask×3 + pytest×7 + pylint×3 = 19/19
- 跨 4 仓库
- swebench_real_lite：100%（CI 83.2–100）

## 环境

APP 2.16.542
warnings=[]
pending=0
余额 ¥7.85