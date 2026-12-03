# 前沿路线 · 第 62 轮：真实 SWE-bench 6/6

## 新实例 pallets__flask-5063

- base commit 182ce3dd…
- 问题：flask routes 缺少 Host 列，不支持 --sort domain
- 离线测试：test_cli_runner().invoke(FlaskGroup, ["routes"])，断言 Host 出现
- before=False（输出无 Host）
- 依赖：blinker

## 修复

- flask/cli.py routes
- --sort 增加 domain
- 输出增加 Host 列（subdomain）
- 9 steps，41.0s，after=True，无回滚

## 汇总

- requests×3 + flask×3
- swebench_real_lite：6/6 = 100%（CI 61.0–100）
- 跨 2 仓库

## 诚实边界

- 离线派生测试 + Python3.13 shim
- 不是官方 SWE-bench harness
- 6 个实例不能代表 SWE-bench 分数

## 环境

APP 2.16.489
warnings=[]
pending=0
余额 ¥2.47