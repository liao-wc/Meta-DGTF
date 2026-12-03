# 前沿路线 · 第 55 轮：真实 SWE-bench 2/2

## 新实例

psf__requests-2317：
- requests 2.4.3
- base commit 091991be…
- issue #2316：Request(b'GET').prepare().method 仍是 bytes，应为 str
- 离线派生测试：prepared.method == 'GET'
- before=False

## Agent 修复

- requests/models.py prepare_method
- 若 method 是 bytes，先 decode('utf8') 再 upper()
- 目标测试通过

## 结果

- after=True，5 steps，34.1s，无回滚
- 直接测试 PASS

## 汇总

- psf__requests-3362：PASS（9 steps，36.4s）
- psf__requests-2317：PASS（5 steps，34.1s）
- swebench_real_lite：2/2 = 100%（CI 34.2–100）

## 诚实边界

- 单仓库（requests）两个实例
- Python3.13 兼容 shim
- 离线派生测试，不是官方 SWE-bench harness
- 不能据此宣称 SWE-bench 分数

## 环境

APP 2.16.486
warnings=[]
pending=0
余额 ¥6.04