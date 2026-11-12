# 目标轮 2 · Lead 验证与修复记录

日期：2026-11-13 00:06（Asia/Shanghai）
执行会话：App「DSH 本对话」入口会话（Lead），目标轮 2/256

## 本轮改动

1. 新增 `scripts/_acceptance_gate.py`：验收单飞锁 + App 稳定门。
   - 同一时刻只允许一个验收/检查套件运行，避免并发套件互相改写
     `dgtf_memory/agent_console/super_agent_unified_control.json`、互相取消任务；
   - 开始前等待 App 健康且 DSH 探测连续 3 次稳定，避开 App 重启竞态；
   - 被占用时输出 `{"skipped": "acceptance_busy"}` 并以退出码 3 退出。
2. `scripts/run_super_agent_acceptance.py`、`scripts/super_agent_acceptance_matrix.py`
   接入上述门控（矩阵 HEAD 已含）。
3. `dgtf_app/server.py`：
   - `_super_agent_unified_heal`：深探被占用（state=busy）时退避重试 6 次，
     并按深探/端口结果强制刷新组件健康缓存，避免把已恢复的 DSH 误报为不可用；
   - `_dsh_health_probe_once`：RPC 探针超时由固定 3s 改为递增 (3s, 6s, 10s)，
     消除负载下 DSH 忙（实测 RPC 8.6s）被误判为 `not_dsh` 的问题。

## 验证

隔离验收矩阵（带锁、--with-complex --with-recovery）：

```text
[PASS] health / dsh_health / components / four_loop / goal_binding
[PASS] app_action_map / local_simple / local_complex / heal / recovery
10/10 PASS
runs/super_agent_acceptance/20261113_000107/report.json
```

关键修复前后对比：

| 用例 | 修复前 | 修复后 |
|---|---|---|
| dsh_health | FAIL（rpc 3008ms 超时 → not_dsh） | PASS（递增超时，rpc 8.6s 也能通过） |
| components | FAIL（缓存旧值 dsh=false） | PASS |
| heal | FAIL（dsh_health_not_ok） | PASS（重试 + 缓存刷新） |
| recovery | FAIL（needs_recovery_before=null） | PASS（目标归属修复后） |
| 并发验收 | 多套件互相干扰、App 重启竞态 | 单飞锁 + 稳定门 |

## 提交

```text
ff4d709 fix(agent): App 2.11.33 验收单飞锁与 DSH 探针递增超时
```

提交内容：scripts/_acceptance_gate.py、全量验收/矩阵门控、server.py 自愈与探针修复、
app_release NAMING 正则、恢复 _w6_analyze.py/_run_v1230_w6.py（audit70 F4 消费者）、
版本与快照文档同步（App 2.11.33 / 引擎 V2.4.1）。

提交后复核：App health ok（2.11.33，commit ff4d709）、DSH rpc 802ms ok、
app_version_check ok、fast_gate 31/31 PASS。

## 剩余项

1. 全量验收套件（10 套）在稳定窗口再跑一遍，确认无回归。
2. `scripts/_acceptance_gate.py` 需要随代码提交（HEAD 已引用，本轮已补交）。
3. App 重启仍会打断正在执行的统一任务；建议把「重启」纳入统一控制状态机（标记 interrupted 并自动恢复）。
4. `local_autonomy` 警告仍未处理。
