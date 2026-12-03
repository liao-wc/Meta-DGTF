# 前沿路线 · 第 135 轮：真实 SWE-bench 15/15

## 新实例 pytest-dev__pytest-7373

- base commit 7b77fc08…
- 问题：跨文件动态 skipif 表达式缓存
  两个模块 skip=True/False，同一次运行第二个仍被跳过
- 离线测试：两个模块 @pytest.mark.skipif("skip")
  期望 1 passed 1 skipped
- before=False（2 skipped）

## 修复

- _pytest/mark/evaluate.py 的 cached_eval
- 移除以表达式为键的跨模块缓存
- 每次重新编译/eval，按当前模块 globals 求值
- 12 steps，62.7s，after=True，无回滚

## 汇总

- requests×6 + flask×3 + pytest×6 = 15/15
- swebench_real_lite：100%（CI 79.6–100）
- 跨 3 仓库

## 环境

APP 2.16.525
warnings=[]
pending=0
余额 ¥16.60

## 依赖

pytest6.2 仓库需要 py1.11/atomicwrites/more-itertools（已安装）