# 前沿路线 · 第 141 轮：真实 SWE-bench 16/16

## 新实例 pytest-dev__pytest-7168

- base commit 4787fd64…
- 问题：saferepr 遇到 broken __getattribute__ 对象时
  _format_repr_exception 再次访问 __class__ 触发 RuntimeError
- 离线测试：saferepr(SomeClass) 必须返回占位串
- before=False（子进程崩溃）

## 修复

- _pytest/_io/saferepr.py _format_repr_exception
- 类名获取包 try/except
- fallback 到 type(obj).__name__
- 8 steps，51.0s，after=True，无回滚

## 汇总

- requests×6 + flask×3 + pytest×7 = 16/16
- swebench_real_lite：100%（CI 80.6–100）

## 环境

APP 2.16.527
warnings=[]
pending=0
余额 ¥15.33