# 目标轮 30 · 全量探针 case0 全绿（26/26，V2.4.1）

日期：2026-11-13 21:55（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：30

## 探针进展（PID 17328，增量证据版，修复后引擎）

- **CASE route=0 已完成**：wall 399.0s（空闲窗口明显更快），**pass 26 / fail 0**，
  meta.engine_version = V2.4.1，18 项检查全过。
- 增量 partial 证据已更新（21:52:57，cases_done=1）。
- 当前进入 CASE route=0,1；其余 both/all 待跑，预计 45-60 分钟完成。

## 关键修复复核

- 引擎 `_layer_goal_now` 跨访问 goal_trace 污染修复 + P2g 区间判据（提交 ec35565）：
  case0 已无任何 FAIL（此前 case1 的 3 项失败来自这两处问题）。

## 验证

| 项目 | 结果 |
|---|---|
| case0 | pass 26 / fail 0（V2.4.1） |
| 增量证据 | partial 21:52:57 更新（cases_done=1） |
| fast_gate | 32/0（21:49:58） |
| 发布门禁 | PASS 28 / FAIL 3（等待 probe latest 全绿） |
| 并行会话 | 62753f6：local_autonomy 区分设计形态与故障，health 假告警修复 |

## 剩余（下一轮）

1. 全量跑完 → check_probe_evidence.py 核验 → sync_readme_numbers --write → 发布门禁（预期 PASS 30 / FAIL 1-2）。
2. 复跑 final_acceptance --skip-service。
3. 事实语料战役 + acceptance 质量子门。
4. 打标签 app-V2.11.x / V2.4.1。
