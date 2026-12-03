# 前沿路线 · 第 56 轮：真实 SWE-bench 3/3

## 新实例 psf__requests-1963

- base commit 110048f9…
- 问题：resolve_redirects 后 response.request 方法未更新（303/307 应为 GET）
- 离线派生测试：test_requests_are_updated_each_time（无网络）
- before=False

## Agent 修复

1. requests/sessions.py resolve_redirects：
   每次 send 后 req = prepared_request，下一轮基于实际发送请求
2. vendored ssl_match_hostname：相对导入，修复 Python 3.13 导入

## 结果

- after=True
- 11 steps，43.3s
- 无回滚
- 目标测试 PASS

## 汇总

- 3362 PASS（9 steps，36.4s）
- 2317 PASS（5 steps，34.1s）
- 1963 PASS（11 steps，43.3s）
- swebench_real_lite：3/3 = 100%（CI 43.8–100）

## 诚实边界

- 单仓库 requests 三个实例
- Python3.13 shim
- 离线派生测试，不是官方 harness
- 不能宣称 SWE-bench 分数

## 环境

APP 2.16.486
warnings=[]
pending=0
余额 ¥5.86