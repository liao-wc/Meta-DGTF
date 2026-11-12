# App V2.11.33 发布说明

日期：2026-11-13
主题：验收单飞锁 + DSH 探针递增超时（验收并发互斥与忙时误判修复）

## 改动

- 新增 `scripts/_acceptance_gate.py`：验收单飞锁 + App 稳定门。
  - 同一时刻只允许一个验收/检查套件运行，避免并发套件互相改写
    `dgtf_memory/agent_console/super_agent_unified_control.json`、互相取消任务；
  - 开始前等待 App 健康且 DSH 探测连续 3 次稳定；
  - 被占用时输出 `{"skipped": "acceptance_busy"}` 并以退出码 3 退出。
- 全量验收 `scripts/run_super_agent_acceptance.py` 与隔离矩阵
  `scripts/super_agent_acceptance_matrix.py` 接入门控。
- `_super_agent_unified_heal`：DSH 深探被占用（state=busy）时退避重试 6 次，
  并按深探/端口结果强制刷新组件健康缓存，避免把已恢复的 DSH 误报为不可用。
- `_dsh_health_probe_once`：RPC 探针超时由固定 3s 改为递增 (3s, 6s, 10s)，
  消除负载下 DSH 忙（实测 RPC 8.6s）被误判为 `not_dsh` 的问题。

## 验证

隔离验收矩阵（带锁，--with-complex --with-recovery）：10/10 PASS

```text
health / dsh_health / components / four_loop / goal_binding
app_action_map / local_simple / local_complex / heal / recovery
runs/super_agent_acceptance/20261113_000107/report.json
```

修复前后：dsh_health FAIL（rpc 3008ms 超时→not_dsh）→ PASS；components FAIL（缓存旧值）→ PASS；
heal FAIL（dsh_health_not_ok）→ PASS；recovery FAIL → PASS；并发验收由互相干扰 → 单飞互斥。
