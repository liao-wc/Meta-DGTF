# 前沿路线 · 第 90 轮：真实 SWE-bench 14/14

## 新实例 pytest-dev__pytest-8365

- base commit 4964b468…
- 问题：tmpdir basetemp 用 getpass.getuser()，Windows 非法用户名导致 mkdir OSError
- 离线测试：USERNAME=os/<:*?;>agnostic + --assert=plain
- before=False（OSError WinError 123）

## 修复

- _pytest/tmpdir.py getbasetemp
- mkdir OSError 时回退 pytest-of-unknown
- 6 steps，47.3s，after=True，无回滚

## 汇总

- requests×6 + flask×3 + pytest×5 = 14/14
- swebench_real_lite：100%（CI 78.5–100）

## 环境

APP 2.16.495
warnings=[]
pending=0
余额 ¥23.19