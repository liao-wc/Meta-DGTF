# 目标轮 39 · 卡死守卫树 CPU 修复 + 证据合并工具 + both 重跑

日期：2026-11-13 22:45（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：39

## 事故：全量探针再次被外部终止

- 22:25 起 probe 进入 CASE route=0,1,all；22:39 探针父进程消失（PID 17328 退出），
  partial 未再更新，all case 未完成；
- 前一次同样现象：case both 引擎退出码 4294967295（-1，被终止）。

## 根因修复（本轮）

1. **`scripts/acceptance_stall_guard.py` 只看父进程 CPU → 误杀长跑器**：
   probe / fact_corpus_batch 真正干活的是引擎子进程，父进程 CPU 很低，守卫
   `--stall --kill` 会把它判成卡死并杀掉（上一轮我们把这两个名字加入了 STALL_NAMES）。
   修复：新增 `_tree_cpu()`，用「进程树累计 CPU」判定，子进程在跑就不算卡死。
2. **新增 `scripts/merge_probe_evidence.py`**：把按 case 分批跑的 partial 证据合并为
   全量 latest（按 case 去重、校验 engine 版本与四 case 齐全、逐层 checks 重算
   pass/fail、要求 fail=0 且无 not_run）。这样单 case 被中断不再需要整轮 60-100 分钟重跑。

## 当前动作

- 已用修复后引擎重启 **case both 单跑**（PID 23144，`--only both`，
  `--evidence runs/_probe_both_fix.json`，预计 18 分钟）。
- 已有全量 partial：case 0（26/0）、case 1（26/0）绿；both 待补、all 待补跑。

## 剩余（下一轮）

1. both 完成后补跑 all（`--only all`）；用 `merge_probe_evidence.py` 合并
   `_layer_goals_probe_latest_partial.json` + both + all → latest；
2. `check_probe_evidence.py` 核验（V2.4.1、fail=0）→ `sync_readme_numbers --write`
   → 复跑发布门禁（预期 PASS 30+ / FAIL ≤2）；
3. 复跑 final_acceptance；事实语料战役；打标签。
