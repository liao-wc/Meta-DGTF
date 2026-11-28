# 25 分钟并发 soak + 审计链修复（2026-11-28）

## soak

```text
时长：25 分钟
samples：92
errors：0
failed_delta：0
max_active：1
health warnings：[]
```

## soak 发现

```text
audit.ok=false
broken：row 1264 reason=prev
原因：并发 _audit 无跨进程锁，读 prev 与追加交错
```

## 修复

```text
AUDIT_FILE 跨进程锁（msvcrt.locking）
读 prev 与追加在同一锁内
repair_audit()：备份后重算整条 prev/hash 链
```

## 修复结果

```text
before：ok=false，rows=2024，broken=[row1264]
repair：repaired=760，备份 audit.jsonl.bak_20261128_231909
after：ok=true，rows=2024，broken=[]
```

## 套件

```text
soak 期间 7/7（6 done + 1 预期 failed）
```