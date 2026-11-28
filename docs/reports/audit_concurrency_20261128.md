# 审计链并发验证（2026-11-28）

## 6 进程并发写

```text
workers：6
rows/worker：30
expected：180
actual：180
verify.ok：true
broken：[]
```

## 真实套件后

```text
套件：7 / 7
审计链：ok=true，rows=2086，broken=[]
```

## 说明

跨进程锁生效：
并发 audit 写入不再断链，
真实自主动作后链仍完整。