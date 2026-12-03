# 前沿路线 · 第 151 轮：锁审计哈希链 4/4

## 新能力

lock_api_audit.jsonl 每条记录：
- prev = 上一条 hash
- hash = sha256(规范化记录含 prev)
- checkpoint 文件记录 hashed 行数与最后 hash

/api/agent/locks?action=verify：
- 校验 hash/prev 链
- 检测篡改（hash_mismatch）
- 检测尾部截断（truncated）
- 兼容历史无 hash 行（legacy 计数）

## 评测

1. 追加 2 条 → verify ok ✅
2. 篡改首条 → hash_mismatch ✅
3. 删除末条 → truncated ✅
4. 单条链 → ok ✅

4/4 = 100%（CI 51.0–100）
API verify 实测：ok，checked=2，legacy=2

## 修复

- 首版验证把 prev 先删再算哈希 → 全部 mismatch
- checkpoint 计入 legacy 行导致 truncated 误报 → 只统计 hashed 行

## 发布

APP 2.16.538
warnings=[]
pending=0
余额 ¥11.01