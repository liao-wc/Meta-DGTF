# 启动/重启耗时实测 + 2.15.99 全量验收刷新 · Round 36（2026-11-20 夜间）

> 本轮两件事：(1) 实测 App 启动/重启耗时并澄清「重启后 5-12s 不可用」的假象；
> (2) 在 App 2.15.99（静态 gzip / SWR / 质量索引落盘缓存 / 收紧预算）上重跑 50 步完整验收。

## 1. 启动 / 重启耗时实测

| 阶段 | 实测 |
|---|---|
| `/api/app/restart` 应答 | **30-81ms** |
| 旧进程保持服务 → `os.execv` 替换 | 0.8s（固定 sleep） |
| 新进程 TCP 绑定 | 约 0.1-0.5s（`execv` 后立即） |
| 全量冷启动就绪（含 DSH 探测缓存） | 数秒内，取决于 DSH RPC |

**澄清**：此前观察到的「重启后 5-12s 内 /api/health 失败」是**口令轮换**造成的 401，
不是启动慢：无 `--token`/`DGTF_ACCESS_TOKEN` 时 App 每次启动随机生成新口令并写
`dgtf_memory/.access_token`；旧标签页/旧脚本持旧口令会连续得到 401，直到按新文件重读。
需要跨重启稳定口令时，显式设置 `DGTF_ACCESS_TOKEN` 或用 `--token` 启动（属于安全权衡，
未擅自改变默认行为）。

## 2. 50 步完整验收（App 2.15.99，21:14-21:35，约 21min）

| 步骤 | 耗时 | 状态 |
|---|---|---|
| fast_gate | 44.7s | PASS（38/38） |
| app_perf_budget | 3.4s | PASS（18 项延迟+体积预算） |
| v2_tests | 308.6s | PASS |
| app_selftest | 41.6s | PASS |
| fused_full_chain | **441.3s** | PASS |
| auto_mode_local / e2e_app_local | 66.6s / 62.9s | PASS |
| sa_arch_e2e / sa_autonomy_gaps | 0.6s / 32.9s | PASS |
| fx_anchor_replay | 0.3s | SKIP（历史包缺失，唯一 SKIP） |

**FINAL ACCEPTANCE: PASS 49 / SKIP 1 / FAIL 0（50 steps）→ ALL GUARDS PASS**
本次为 App 2.15.99 的真实验收证据（`docs/acceptance_latest.json` 21:35 更新）。

## 3. 验证

| 项 | 结果 |
|---|---|
| fast_gate | **38/38 PASS** |
| app_full_check | ok=true，55 项，fails=[] |
| perf_sa_gate | PASS 6/6（app dry p95 38.5ms） |
| audit_snapshot_numbers | 23/23 |
| 系统检查 | ok=true，26 项，fails=[] |
| 版本 | App **2.15.99**（本轮无运行时改动） |

## 4. 后续

1. 若希望重启后旧标签页自动恢复，有两种方案（均需用户确认）：
   a) 部署时固定 `DGTF_ACCESS_TOKEN`（安全权衡）；
   b) 前端在 401 时引导用户用新地址重开（不弱化口令随机性）。
2. 可把「重启耗时」纳入性能快照（当前实测已足够快，无需优化）。
