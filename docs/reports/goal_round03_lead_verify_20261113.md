# 目标轮 3 · Lead 验证与修复记录

日期：2026-11-13 00:40（Asia/Shanghai）
执行会话：App「DSH 本对话」入口会话（Lead），目标轮 3/256

## 本轮改动（App 2.11.34 / 2.11.35）

1. **DSH 健康探针并发去重**（2.11.34）
   - 新增 `_DSH_PROBE_LOCK`：真探同一时刻只跑一个，抢不到的调用复用上次快照（`probe_reused=True`）；
   - `_DSH_HEALTH_TTL` 20s → 45s，降低后台刷新频率；
   - 深探抢锁失败时若最近快照 ok 则复用（`busy_reused_cache`），不再直接把 ok 改 false。
2. **路由前等待 DSH 缓存预热**（2.11.35）
   - `_agent_route` 在快照 unknown 时最多等 3s 让后台刷新预热，仍不可用再用已知 base 做端口探测兜底；
   - 修复 App 重启后「检查当前项目状态」被误路由到本地模型的问题。
3. 版本与发布文档：App 2.11.34 / 2.11.35 发布说明、CHANGELOG、NAMING、README/快照/矩阵/总览同步；
   `scripts/app_release.py` 的 NAMING 正则已可自动跟随 x.y.z 版本。

## 验证

| 项目 | 结果 |
|---|---|
| `local_sa_e2e`（路由修复后） | PASS 30.0s，route_ok=true |
| `v2_chain` / `v2_auto_route` / `unified_route` | PASS |
| 隔离矩阵（本轮采样，7 项） | health/dsh_health/components/four_loop/goal_binding/app_action_map/local_simple 全 PASS |
| fast_gate | **31/31 PASS** |
| App | 2.11.35，health ok，commit 653cf1e |
| 上一轮完整矩阵（对照基线） | 10/10 PASS（runs/super_agent_acceptance/20261113_000107） |

## 关键发现：并行工作会话会强杀验收进程

本轮多次全量验收进程以退出码 -1 静默消失。排查定位到并行的 Super Agent 工作会话执行：

```powershell
Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'python' -and
  ($_.CommandLine -like '*acceptance*' -or $_.CommandLine -like '*check.py*') } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
```

即它会在跑自己的矩阵前清理“外部验收进程”。这是并发写入/并发验收的另一层冲突，
单飞锁只能互斥自愿遵守的套件，挡不住外部强杀。

## 剩余项

1. **排他窗口跑一次完整 10/10**：需要并行工作会话停止活动（或约定它不清理外部验收进程）。
2. `local_autonomy` 警告：配置 `dsh_super_agent_takeover=true` 使 `dsh_required=true`，
   按设计会关闭“完全本地自主”判定；需确认该取舍。
3. App 重启仍会打断在途统一任务，建议把重启纳入统一控制状态机（标记 interrupted 并自动续跑）。
4. 验收矩阵/全量套件建议加“整体看门狗 + 外部强杀检测”，记录被强杀则报告 partial 而非 ok。
