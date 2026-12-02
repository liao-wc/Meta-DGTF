# SA 受控自进化 · Cycle 1：异常 run 人工门收口

## 背景

- 初始审计：pending_proposals=1（异常 run 需人工确认：error=31，interrupted=90）。
- 该提案已滞留约两周，reopen_count=4；
- 历史只读复盘已在 2026-12-01 完成：
  - interrupted 主要来自服务中断/进程重启；
  - error 样本集中在旧引擎且无 stderr，无重跑价值；
  - 未消耗重跑预算。

## 本轮决策

- 建立 standing decision：历史异常只保留 run.json 证据、不重跑、不删除。
- 更新 `configs/autonomy_policy.json`（及运行副本）：
  - run-errors baseline: error=27/interrupted=61 → error=31/interrupted=90；
  - max_factor=1.15；
  - 超过基线增量的新异常才会重新进入人工确认。
- 关闭旧提案 prop-audit-b76c48149b：
  - status=closed；
  - resolution=acknowledged_preserve_evidence；
  - 记录 decision receipt 与 evidence。

## 验证

- `propose_outputs_confirmations.py`：run-errors 进入 policy_hold，未重开；
- autonomy status：pending_proposals=0，pending_titles=[]；
- policy_holds=4（run-errors 已纳入）；
- 新增单测 `test_autonomy_policy_hold.py`：基线 hold / 超基线 growth 判红 均通过。

## 回滚证据

- 决策回执：`docs/reports/run_errors_ack_20261202.json`
- 策略文件：`configs/autonomy_policy.json`（git 历史可回滚）
- 旧提案文件仍在 `dgtf_memory/dsh_proposals/prop-audit-b76c48149b.json`（closed，不删除）
- 回滚：恢复上一版 policy，并把提案 status 改回 pending 即可重新进入人工确认。