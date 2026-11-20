# 全局性能分析与优化 · Round 22（2026-11-20 下午，App 2.15.94）

> 承接 Round 21 全量验收的 2 个红项：app_selftest 已修，本轮修复 sa_arch_e2e。

## 1. 根因

- `looks_like_control()` 原来只要任务文本命中**一个视图别名**就判为控制操作。
- 「架构E2E演练：确认 11 层与发布产物」含别名「产物」⇒ 被判成「打开产物库」，
  dry_run 走 ActionRuntime（kind=app_actions）而非架构 dispatch，
  于是没有 11 层 arch / publication / run 目录 ⇒ `sa_arch_e2e` 判红。
- 该步骤此前因服务离线一直记 SKIP，Round 21 首次实跑才暴露。

## 2. 修复

| # | 改动 | 文件 | 验证 |
|---|---|---|---|
| 1 | 视图别名 + UI 意图动词（打开/查看/切到/刷新…）才判控制；或任务 ≤8 字的纯视图名；操作别名（重启/刷新）不变 | dgtf_super_agent/src/dgtf_arch/action_runtime.py | 控制分类 7 例单测全对（E2E 长任务→False，打开/查看/重启→True） |
| 2 | 重启 App 后复跑 `scripts/test_sa_arch_e2e.py` | — | **PASS**：status_done / layers_11 / layer_ids / published / files / signoff 全 true；run 目录 `dgtf_memory/super_agent_runs/sa-74319736d5` |

## 3. 验收红项收敛

| 红项 | Round 21 | 本轮 |
|---|---|---|
| app_selftest | FAIL（R45 判据旧字符串） | 已修：**PASS 582 / 0** |
| sa_arch_e2e | FAIL（误路由） | 已修：**PASS 全 9 项** |
| 其他 FAIL | 0 | 0 |

## 4. 验证

| 项 | 结果 |
|---|---|
| 版本 | 2.15.94，app_version_check 通过，实机 health 返回 2.15.94 |
| audit_snapshot_numbers | 23/23 PASS |
| app_full_check / 系统检查 / fast_gate / perf gate | 见本轮收尾 |

## 5. 仍待优化

1. 全量验收 2,070s 中 fused_full_chain 占 1,232s：可评估抽样/缓存缩短反馈（下一轮候选）。
2. 质量 KPI：verified 22.1%、answer_ready=false 82%（需人工/双盲确认口径）。
