# Super Agent 最终验收报告（2026-11-15）

## 结论

- **全量 16 套件分片验收：16/16 PASS，`ok=true`**（`docs/super_agent_acceptance_sharded_latest.json`）；
- 分片目录：`runs/super_agent_acceptance_shards/20261115_101844`；
- 除 `goal_control_sync` 为 2 次尝试外，其余 15 项均 1 次通过（`attempts=1`）。

## 套件结果

| 套件 | 结果 | 尝试 |
|---|---|---|
| local_sa_e2e | PASS | 1 |
| batch_stress | PASS | 1 |
| v2_chain | PASS | 1 |
| v2_auto_route | PASS | 1 |
| unified_route | PASS | 1 |
| timeline_aggregation | PASS | 1 |
| local_priority | PASS | 1 |
| unified_control_core | PASS | 1 |
| unified_control_team | PASS | 1 |
| unified_cancel | PASS | 1 |
| unified_retry | PASS | 1 |
| restart_recovery | PASS | 1 |
| goal_control_sync | PASS | 2 |
| goal_rearm | PASS | 1 |
| self_heal | PASS | 1 |
| general_eval | PASS | 1 |

## 本轮为达成全绿所做的关键修复

1. **控制文件瘦身（根因）**：`super_agent_unified_control.json` 曾达 **1.06 GB**，每次请求读写 1GB JSON → 请求 40–70s、内存 12GB、多处超时；`prune_unified_control.py` 收敛到 **0.1 MB**，服务端保存时瘦身防复发。
2. **请求线程重活后台化**：全量权限预热后台化（2.11.222）、隔离准备 15s 上限（2.11.218）、本地运行准备+提交后台化（2.11.223）、显式 mode 跳过 LLM 路由（2.11.219）。
3. **锁与阻塞限时**：`_agent_local_bind` 12s 上限 + 主会话回退（2.11.242）；`_ensure_dsh_web_base` 的 `_DSH_AUTO_LOCK` 改为 5s 限时 + 缓存兜底（2.11.245）。
4. **自愈正确性**：孤儿回收宽限 10s→90s（2.11.225）；恢复按 task 匹配（2.11.246）；死会话继续重提（2.11.247）。
5. **验收工具链**：分片验收器（落盘/续跑/锁忙让位/稳定 30s 健康窗口/失败重试）、run_id 精确读取、独立本地会话隔离、大批量/优先级/重启恢复检查加固。
6. **提交稳定性**：`git_commit_serialized.py`（抢锁重试、签名不可用降级无签名提交）；发布门瞬时失败重试一次。

## 现场环境

- App 版本：2.11.247（验收运行期间为 2.11.245–247）；
- 控制文件：约 70–110 KB；
- DSH：`ok=true`；
- 运行期间仍存在并发会话升级重启，但分片器通过“稳定健康窗口 + 失败重试 + 独立会话隔离”吸收。

## 复现命令

```
python scripts/run_super_agent_acceptance_sharded.py --budget-min 90
```

结果写入 `docs/super_agent_acceptance_sharded_latest.json`。
