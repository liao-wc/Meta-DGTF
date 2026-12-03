# 前沿路线 · 第 75 轮：真实 SWE-bench 8/8

## 新实例 psf__requests-2674

- base commit 0be38a0c…
- 问题：HTTPAdapter.send 未包装 urllib3 ClosedPoolError
- 离线测试：mock 连接池抛 ClosedPoolError
  期望 requests.exceptions.ConnectionError
- before=False（裸 ClosedPoolError）

## 修复

- adapters.py 导入 ClosedPoolError
- send 异常链新增 except ClosedPoolError → ConnectionError
- 9 steps，35.4s，after=True，无回滚

## 汇总

- requests×5 + flask×3
- swebench_real_lite：8/8 = 100%（CI 67.6–100）

## 环境

APP 2.16.494
warnings=[]
pending=0
余额 ¥28.84