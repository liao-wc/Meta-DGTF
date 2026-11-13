# 目标轮 28 · 引擎/P2g 修复后全量探针重启

日期：2026-11-13 21:47（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：28

## 本轮进展

- 已入库（提交 ec35565）：
  - 引擎 `_layer_goal_now` 跨访问 goal_trace 污染修复（同一 run 内多次访问层时清空旧历史）；
  - 探针 `P2g` 改为区间判据「want_rounds ≤ rounds_run ≤ 判据上限」（少跑才红；
    引擎提前判到可判定即停 3 圈不再误判红）。
- 已完成 case1 修复验证（修复前 fail 3 → 修复后 **pass 24 / fail 1**，唯一失败项即 P2g 口径）。
- P2g 修正后重启**全量 4-case 探针**（PID 17328，`--rounds 2 --timeout 1800`，
  日志 runs/_probe_full4.log）；预计 50-70 分钟。

## 验证

| 项目 | 结果 |
|---|---|
| 引擎 goal_trace 修复 | case1 单跑 P4/P4b 转绿（trace 条数与圈号 1..N 对齐） |
| P2g 区间判据 | 编译通过；全量跑中验证 |
| fast_gate | 32/0（21:29:17） |
| 发布门禁 | PASS 28 / FAIL 3（等 probe 全绿证据） |
| 目标状态 | active（revision 11，armed） |

## 剩余（下一轮）

1. 全量探针结束后 `check_probe_evidence.py` → sync → 发布门禁（期望 PASS 30 / FAIL 1-2）；
2. 复跑 `final_acceptance --skip-service` 刷新 acceptance；
3. 事实语料战役 + acceptance 质量子门；
4. 打标签 app-V2.11.x / V2.4.1。
