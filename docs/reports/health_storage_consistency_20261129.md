# 存储一致性接入健康面板 + 原子写加固（2026-11-29）

## App 2.16.144

```text
health 新增 storage_consistency：
  ok / present / age_s / goals / memory / audit
读取 docs/reports/storage_consistency_latest.json
超过 1 小时视为 stale，进入 warnings
```

## 真实并发缺陷

```text
goals.json 原子替换偶发 PermissionError WinError 5，
导致 tick finish 抛异常（bg_errors 告警）。
```

## 修复

```text
_atomic_write 重试 40 次（指数退避），
仍失败则退化为持锁直接写；
test_goal_store_atomic：replace 前 3 次失败仍成功。
```

## 验证

```text
App：2.16.144，commit c0d19ba5
warnings：[]
checks.storage_consistency：true
storage：ok，goals 449，memory 1342，audit 5174
```