# 前沿路线 · 第 144 轮：陈旧写锁超时恢复 4/4

## 新能力

write_file 锁检测：
- 锁已存在且 mtime 超过 600s → 自动删除并重新加锁
- 返回 stale_lock_recovered=true
- 新鲜锁仍返回 write_locked（带 age_s）

## 评测

1. 1 小时前旧锁 → 自动回收并写入 ✅
2. 旧锁被删除 ✅
3. 新鲜锁 → 拒绝 ✅
4. 无锁写入 → 正常，stale_lock_recovered=false ✅

4/4 = 100%（CI 51.0–100）

## 发布

APP 2.16.529
warnings=[]
pending=0
余额 ¥13.87

## 限制

- 超时阈值固定 600s，长任务可能误回收
- 锁只防 agent 内部，不防外部
- 崩溃遗留锁仍要等超时