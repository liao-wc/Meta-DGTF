# 真实业务第6轮：守护链路巡检

## 场景

- 读取 DSH 守护/SA 总守护状态。
- 通过 /api/sa/chief_guardian 切换并验证总守护在线。

## 实测

- DSH guard：enabled，interval=43200，checks=138，completion_status=completed，last_error 空。
- chief guardian：enabled=true，online=true，pid=15340，heartbeat_age=1.6~2.0s，ticks 6122~6119。
- 巡检报告存在：docs/reports/patrol_20261201_0935_经济.md。
- health warnings=[]。

## 发现

- 总守护 project_ok=false。
- anomalies：app_restart_hot(high)、external_automation_unresolved(med)、evidence_stale×3(low)。
- app_pid_changes_1h=16，outages_1h=15，app_uptime_s=103.4。

## 根因

- 今天为发布/修复连续重启 App 16 次，触发高层 restart storm 告警。
- 这是守护的正确行为，不是代码 bug；静默窗口后 pid_changes_1h 会自然衰减。
- 不为清零而重置守护指标。

## 结论

- 守护控制、心跳、巡检完成状态均正常。
- project_ok 需等重启风暴衰减后恢复；后续避免不必要重启。