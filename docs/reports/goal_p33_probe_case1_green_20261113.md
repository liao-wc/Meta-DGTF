# 目标轮 33 · 探针 case1 转绿（47/0，V2.4.1），修复验证通过

日期：2026-11-13 22:10（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：33

## 探针进展（PID 17328，修复后引擎 + P2g 区间判据）

| case | 结果 |
|---|---|
| route=0 | pass 26 / fail 0，wall 399.0s |
| route=0,1（此前 fail 3 的 case） | **pass 26 / fail 0，wall 854.2s** —— goal_trace 修复 + P2g 区间判据验证通过 |
| route=0,1,both | 真跑中 |
| route=0,1,all | 待跑 |

增量 partial 证据：`cases_done=2`、**pass 47 / fail 0 / not_run 空**、
`meta.engine_version=V2.4.1`（22:07:11 落盘）。

## 验证

| 项目 | 结果 |
|---|---|
| 引擎 `_layer_goal_now` 跨访问污染修复 | case1 由 fail 3 → **fail 0** |
| P2g 区间判据 | case1 rounds_run=3 不再误判红 |
| 增量证据机制 | 每个 case 完成即落盘（21:52:57 / 22:07:11 两次更新） |
| fast_gate | 32/0 |
| 发布门禁 | PASS 28 / FAIL 3（等待 latest 全绿） |

## 剩余（下一轮）

1. both/all 完成后 `check_probe_evidence.py` 核验 → `sync_readme_numbers --write` → 发布门禁（预期 PASS 30 / FAIL 1-2）。
2. 复跑 `final_acceptance --skip-service`。
3. 事实语料战役 + acceptance 质量子门。
4. 打标签 app-V2.11.x / V2.4.1。
