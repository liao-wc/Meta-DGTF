# local_chain 误报修复（Round 39，2026-11-29）

## 现象
```text
sensors 报 local_chain_degraded（med），
但 health.local_autonomy.by_design=true，
真实本地能力由 hybrid 三车道承载；
8772/8773 legacy 链已退役。
```

## 根因
```text
1. sensors 读取的是 health.local_chain（legacy 原始读数），
   而不是 local_autonomy 的复合判定。
2. 旧代码读错字段名 local_chain 而不是 local_autonomy，
   导致长期恒为空并可能误报。
```

## 修复
```text
1. sensors 同时读取 local_chain / local_autonomy；
2. 若 local_autonomy.by_design=true，则不再报 local_chain_degraded；
3. 真实退化（by_design=false）仍会报。
```

## 验证
```text
collect(check_app=True)：
  app.ok=true，version 2.16.146，health_ok=true，failed_checks=[]
  anomalies 只剩 git_dirty（info）
  local_chain_degraded 已消失
```

## 说明
```text
这不是把故障藏起来：by_design=false 时仍会报；
legacy 8772/8773 未启动是 hybrid 部署的设计结果。
```