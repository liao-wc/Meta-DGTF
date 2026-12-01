# 真实业务第13轮：并发稳定性与守护观察

## 并发快车道

- 10 路并行 unified run 算术请求。
- 10/10 正确，全部 fast_lane=local_arithmetic。
- 总耗时 239ms；单请求 26–158ms。
- 余额前后均 3.86，DELTA=0。
- health warnings=[]。

## 守护观察

- chief guardian：online，heartbeat 26.5s，ticks 6253。
- project_ok=false。
- anomalies：app_restart_hot(high)、external_automation_unresolved、evidence_stale×3。
- app_pid_changes_1h=15，outages_1h=16，uptime=109.8s。

## 判断

- 15 次重启来自今天的发布/修复测试，守护告警正确。
- 不重置指标、不降级告警，避免掩盖真实 flapping。
- 静默 1 小时后 pid_changes_1h 自然衰减。

## 结论

- 并发快车道稳定、零成本、低延迟。
- 守护仍真实反映重启风暴，待时间衰减。