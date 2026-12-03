# 前沿路线 · 第 86 轮：真实 SWE-bench 11/11

## 新实例 pytest-dev__pytest-11148

- base commit 2f7415cf…
- 问题：--doctest-modules + --import-mode importlib 下模块被重复导入
- 离线测试：pmxbot 项目子进程 pytest，断言 import_module 是同一模块
- before=False

## 修复

- _pytest/pathlib.py import_path
- ImportMode.importlib 分支先查 sys.modules 并返回
- 5 steps，56.6s，after=True，无回滚

## 汇总

- requests×6 + flask×3 + pytest×2 = 11/11
- swebench_real_lite：100%（CI 74.1–100）

## 环境

APP 2.16.494
warnings=[]
pending=0
余额 ¥25.09