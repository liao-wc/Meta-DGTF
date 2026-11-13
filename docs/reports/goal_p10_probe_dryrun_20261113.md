# 目标轮 10 · 四层探针 dry-run 验收与真跑窗口评估

日期：2026-11-13 16:10（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：10

## 本轮验证

1. **四层探针 runner 自检通过**：`python scripts/local_model/probe_layer_goals.py --dry-run`
   → **23/23 PASS**。覆盖：命令含 --config/--rounds/--route、指向最高版引擎 V2.4.1、
   both/all 带足上游、8772/8773 服务在线、复算实现独立、零 LLM 判据存在。
2. **真跑启动后评估**：以 `--rounds 2 --timeout 900` 启动 4-case 真跑（route=0/1/0,1,both/0,1,all）。
   在并行会话同时运行事实批跑（引擎长跑）的情况下，**单 case route=0 运行约 14 分钟仍未完成**
   （旧记录同类 case 约 134s），即将触及 900s 单 case 超时。为避免产出 `not_run` 污染证据，
   本轮主动终止该次运行；四层 probe 证据维持原状（V2.3.1，2026-11-04）。
3. 发布门禁维持 **PASS 28 / FAIL 3 / N/A 4**：剩余 acceptance（质量子门+时序）、probe（版本/时序）。

## 结论与建议

- 四层 probe 真跑需要**独占 GPU/引擎窗口**（单 case 数分钟级，4 case 串行），
  与并行事实批跑/验收同时运行会被拖到超时；应在排他窗口执行，并把
  `--timeout` 提高到 1800 以上。
- 待并行会话事实批跑结束后，用以下命令重跑并核对证据：
  `python scripts/local_model/probe_layer_goals.py --rounds 2 --timeout 1800`
  产出 `outputs/_e2e_local/_layer_goals_probe_latest.json`（meta.engine_version 应为 V2.4.1），
  再跑 `python scripts/release_process_check.py --pre-tag` 验证「四层 probe 全绿且版本对齐」。

## 剩余（下一轮）

1. 排他窗口重跑四层 probe（V2.4.1），刷新证据并消掉 probe 两项 FAIL。
2. acceptance 质量子门（replay_guard / process_gate）与 acceptance 证据刷新。
3. 发布门禁冲 PASS 30+；打标签 app-V2.11.117 / V2.4.1。
