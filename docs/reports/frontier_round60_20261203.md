# 前沿路线 · 第 60 轮：真实 SWE-bench 5/5

## 新实例 pallets__flask-4045

- Flask，base commit d8c37f43…
- 问题：Blueprint 名称不允许点号，Blueprint('app.ui') 应抛 ValueError
- 离线测试：pytest.raises(ValueError)
- before=False（DID NOT RAISE）

## 修复

- flask/blueprints.py Blueprint.__init__
- if "." in name: raise ValueError(...)
- 7 steps，30.5s，after=True，无回滚

## 汇总

- psf__requests-3362  PASS
- psf__requests-2317  PASS
- psf__requests-1963  PASS
- pallets__flask-4992 PASS
- pallets__flask-4045 PASS
- swebench_real_lite：5/5 = 100%（CI 56.6–100），跨 2 仓库

## 诚实边界

- 离线派生测试 + Python3.13 shim
- 不是官方 SWE-bench harness
- 5 个实例不能代表 SWE-bench 分数

## 环境

APP 2.16.488
warnings=[]
pending=0
余额 ¥4.03