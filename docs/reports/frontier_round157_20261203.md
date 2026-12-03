# 前沿路线 · 第 157 轮：写锁指数退避 3/3

## 新能力

write_file 锁重试升级：
- 次数上限 50（避免无限递归）
- 指数退避：base * 2^attempt，封顶 2s
- attempt 随重试递增
- lock_retry_wait_s 作为 base（默认 0.05）

## 评测

1. 持锁 0.25s 释放 → 退避重试后写入成功 ✅
2. 内容正确 ✅
3. 活锁 + lock_retry=5 → 重试耗尽返回 write_locked，耗时 <3s ✅

3/3 = 100%（CI 43.8–100）

## 里程碑

BENCHMARK_SUMMARY 达到 100 行。

## 发布

APP 2.16.540
warnings=[]
pending=0
余额 ¥8.50

## 限制

- 仍是递归实现（深度≤50，近似安全）
- 无抖动；多写者可能同步重试
- 退避封顶 2s，持锁更久仍失败