# 前沿路线 · 第 145 轮：可配置写锁超时 3/3

## 新能力

write_file 支持 lock_timeout_s（默认 600s）：
- 锁年龄 > lock_timeout_s → 回收
- 新鲜锁返回 write_locked，并带 age_s/timeout_s

## 评测

1. 10s 旧锁 + timeout=5 → 自动回收并写入 ✅
2. 10s 旧锁 + 默认 600 → 拒绝 ✅
3. 无锁写入 → 正常 ✅

3/3 = 100%（CI 43.8–100）

## 发布

APP 2.16.530
warnings=[]
pending=0
余额 ¥13.74

## 限制

- 仍是时间启发式，不是持有者心跳/租约
- 长任务必须显式传大 timeout，否则可能被误回收