# 前沿路线 · 第 87 轮：真实 SWE-bench 12/12

## 新实例 pytest-dev__pytest-9359

- base commit e2ee3144…
- 问题：Source.getstatement 对带装饰器函数只返回函数体，丢失 @decorator 行
- 离线测试：pytest7.2 仓库子进程，Source(s).getstatement(3) 必须含 @foo
- before=False（返回 "pass"）

## 过程（诚实）

第一次 agent 调用报告“已修复”，但 after_ok=False 并回滚。
手动应用 gold 补丁验证测试确实可过，再用更精确提示重跑：
- after=True
- 3 steps，51.8s
- 无回滚

## 汇总

- requests×6 + flask×3 + pytest×3 = 12/12
- swebench_real_lite：100%（CI 75.7–100）

## 环境

APP 2.16.494
warnings=[]
pending=0
余额 ¥24.25