# 前沿路线 · 第 58 轮：跨仓库 SWE-bench 4/4

## 新实例 pallets__flask-4992

- Flask 2.3.0.dev
- base commit 4c288bc9…
- 问题：Config.from_file 缺少 text 参数，tomllib.load 无法以二进制读取
- 离线测试：from_file(path, tomllib.load, text=False) 用运行时 TOML
- before=False（TypeError）

## 修复

- flask/config.py from_file 增加 text: bool = True
- open(filename, "r" if text else "rb")
- 5 steps，33.3s，after=True，无回滚

## 过程说明（诚实）

前 4 次调用因测试 fixture/路径问题失败并回滚：
- 仓库布局多套一层目录
- 测试 TOML 层级写错（[default] vs 顶层）
- agent 误判测试缺 import sys
第 5 次用干净 conftest + 运行时 TOML，一次通过。

## 汇总

- psf__requests-3362 PASS
- psf__requests-2317 PASS
- psf__requests-1963 PASS
- pallets__flask-4992 PASS
- swebench_real_lite：4/4 = 100%（CI 51.0–100），跨 2 个仓库

## 诚实边界

- 离线派生测试 + Python3.13 shim
- 不是官方 SWE-bench harness
- 4 个实例不能代表 SWE-bench 分数

## 环境

APP 2.16.487
warnings=[]
pending=0
余额 ¥4.45