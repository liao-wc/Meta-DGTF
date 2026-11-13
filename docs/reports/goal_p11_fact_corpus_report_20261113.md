# 目标轮 11 · 语料战役进度报告工具与基线

日期：2026-11-13 16:22（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：11

## 本轮交付

- 新增 `scripts/fact_corpus_report.py`：事实语料战役进度统一读数（零 API/零 GPU）。
  - 离线复算 fact packs 的 `standard_all` 达标率、失败层分布、`audit_unrepaired` 行数；
  - 读取 replay 门证据（answered/gaps_cleared/official）；
  - 输出 JSON（可 `--json docs/fact_corpus_report_latest.json` 落盘），便于每轮跟踪。

## 基线读数（本轮实测）

| 指标 | 当前 | 阈值 |
|---|---|---|
| fact packs | 94 | ≥80（已满足） |
| standard_all 达标 | 46/94（0.489） | ≥0.75 |
| audit_unrepaired 行 | 38 | =0 |
| replay answered_now | 31 | ≥80 |
| replay gaps_cleared | 0 | ≥15 |
| replay official_now | 32 | ≥110 |

数学推算：若新增跑次全部 `standard_all=True`，达标率要到 0.75 需约 **98 条**新跑次；
replay 需 **+49 answered / +78 official**。这属于多小时级真跑战役，必须靠批跑器持续积累。

## 并行进展

- 并行会话正用 `scripts/fact_corpus_batch.py --limit 10 --rounds 1 --web on --timeout 900` 跑语料：
  状态文件显示已完成 1 条（Argus 题，约 640s），当前第 2 条引擎运行已超过 15 分钟。
- 单题引擎真跑（route=all + web on）在本机约 10-20 分钟，10 条批量预计 1.5-3 小时。

## 结论

- 语料战役已在推进，但吞吐是瓶颈；建议：
  1. 在 GPU/引擎空闲窗口集中跑批（避免与 probe/acceptance 争用）；
  2. 每完成一批用 `fact_corpus_report.py` 记录读数，观察 standard_all 比率是否随新包上升；
  3. 若新包达标率稳定在 1.0，则只需约 98 条即可过 process_gate 比率阈；
     audit_unrepaired 需要新包审计行全部 repaired 才能归零（旧包 38 行无法回溯）。
- 发布门禁维持 PASS 28 / FAIL 3（acceptance、probe 两项待数据/窗口）。

## 剩余（下一轮）

1. 继续语料战役并周期记录 `fact_corpus_report.py` 读数。
2. 排他窗口重跑四层 probe（V2.4.1，--timeout 1800）。
3. acceptance 刷新（时序）；发布门禁冲 PASS 30+；打标签 app-V2.11.117 / V2.4.1。
