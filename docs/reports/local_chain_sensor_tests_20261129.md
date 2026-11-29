# local_chain 判定双场景单测（Round 40，2026-11-29）

## 改动
```text
把 local_chain 异常判定抽成纯函数：
  _local_chain_degraded(health)
判据：local_chain.ok=false 且
      local_chain.by_design/local_autonomy.by_design 都不为 true
```

## 单测
```text
test_local_chain_by_design_suppressed：
  by_design=true → 不报
test_local_chain_real_degradation_reported：
  by_design=false → 报；ok=true → 不报

test_autonomy_sensors.py：7 passed
```

## 意义
```text
避免 legacy 链退役时长期假告警；
同时保留真实退化报警能力，不是简单静默。
```