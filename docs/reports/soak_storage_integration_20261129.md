# soak 流程并入存储一致性（2026-11-29）

## 修改

```text
scripts/self_soak.py 收尾自动执行：
  scripts/storage_consistency_check.py
报告新增 storage_ok，并纳入 ok 判定。
```

## 短 soak 验证

```text
minutes=1，interval=15
samples：4
errors：0
storage_ok：true
audit：ok，5174 行，broken=[]
ok：true
```

## 意义

```text
以后每次常规 soak 结束都会自动做目标/记忆/教训/审计/健康
五套状态一致性检查，存储漂移会让 soak 直接失败。
```