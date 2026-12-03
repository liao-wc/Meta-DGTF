# 前沿路线 · 第 71 轮：真实 SWE-bench 7/7（不做 P1）

## 用户指令

- 不做 P1 全量 benchmark
- 转向 P2 真实 issue

## 新实例 psf__requests-863

- base commit a0df2cbb…
- 问题：Request hooks 参数/register_hook 不支持“一个 key 对应函数列表”，会被包成 [[f1,f2]]
- 离线测试：纯单元，无网络
- before=False

## 修复

- requests/models.py register_hook
- list/tuple 递归展开，逐个注册
- 7 steps，38.9s，after=True，无回滚

## 汇总

- requests×4 + flask×3
- swebench_real_lite：7/7 = 100%（CI 64.6–100）

## 环境

APP 2.16.491
warnings=[]
pending=0
余额 ¥29.89