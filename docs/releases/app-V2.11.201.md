# App V2.11.201 发布说明

日期：2026-11-14
主题：coordinator 冷启动缓存补齐

## 问题

App 刚重启时 /api/super_agent/coordinator 命中 warming 占位，
只返回 running/by_kind，缺少：

- config
- auto_tune
- recommended_max / current_max
- local/dsh/running_by_kind
- metrics

导致 coordinator 套件在冷启动窗口失败。

## 修复

warming 返回补齐上述字段：

- auto_tune="false"；
- config 读取本地 coordinator 配置；
- recommended/current 使用 min/max；
- local/dsh/running_by_kind/metrics 为空对象；
- team_pending=0、ticket_leases=[]。

## 验证

coordinator 专项复测：

coordinator.ok       PASS
coordinator.bounds   PASS（2..3，recommended=3）
coordinator.signals  PASS
coordinator.metrics  PASS

## 全量 33 复跑说明

本轮全量在 team 套件进程被外部信号中断后出现级联失败，最终 23/33；
未虚报通过。下一轮稳定窗口复跑。

版本号 2.11.200 → 2.11.201，缓存标记 2.11.201-coord-warm。
