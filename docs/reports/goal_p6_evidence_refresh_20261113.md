# 目标轮 6 · 证据刷新（自测/V2）与批跑参数调优

日期：2026-11-13 15:14（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：6

## 本轮验证

| 项目 | 结果 |
|---|---|
| App 自测证据 | 已刷新：**2026-11-13T15:05:54，ok=true，495 / 0**（port 8799 隔离实例） |
| V2 引擎测试证据 | 已刷新：**exit=0，全绿**（scripts/run_v2_tests.py） |
| 发布门禁 --pre-tag | **PASS 27 / FAIL 4 / N/A 4**；自测/V2 的「证据时序」失败已消除 |
| 剩余 FAIL | 1) acceptance 未全绿（replay_guard/process_gate 数据面）且早于引擎构件；2) probe 证据仍 V2.3.1 且过旧；3) fidelity 证据 99.4h 过旧 |
| App | **2.11.112** 运行中，health ok；engine V2.4.1 |

## 本轮改动（提交 e21e810 + 本轮补充）

- 刷新 docs/app_selftest_latest.json（495/0）与 docs/v2_tests_latest.json（全绿），
  同步 README 数字；提交 e21e810 docs(evidence): ...
- scripts/fact_corpus_batch.py 默认参数调优：--rounds 2 改为 1、--timeout 600 改为 900，
  降低单题耗时、避免研究型长题被过早切断。

## 并行会话动态

- 并行工作会话正在跑 scripts/local_model/probe_layer_goals.py --fresh-playbook
  （四层 probe 复跑）与 run_super_agent_acceptance.py；probe 证据刷新由该会话推进中。

## 剩余（下一轮）

1. acceptance：修 replay_guard（answered>=80 / gaps_cleared>=15 / official>=110）与
   process_gate（standard_all>=0.75、audit_unrepaired=0），并用 fact_corpus_batch 累计真实跑次。
2. probe：等并行会话的 fresh-playbook 复跑产出 V2.4.1 证据后校验版本/时序。
3. fidelity_gate 重跑刷新（99.4h 过旧）。
4. 发布门禁冲 PASS 30+；打标签 app-V2.11.112 / V2.4.1。
