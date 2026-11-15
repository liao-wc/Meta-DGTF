# 目标轮 60 · 保真门禁 18 项根因定位（夹具缺失）与探针慢因记录

日期：2026-11-15 11:22（Asia/Shanghai）
目标：Super Agent 生产级闭环 / 统一 Super Agent KEY / App 生产级闭环 / AGI 定位
轮次：60

## 根因

fidelity_gate 18 项失败的多数是 **测试夹具缺失**：
- 消费者脚本（test_state_signals / test_ontology_scheduler / test_layer_scheduler_guard_replay /
  test_ontology_cost / test_zero_categories / test_answer_hygiene / test_ontology_layer_fidelity /
  test_ontology_scheduler_goal / traversal_*）读取 `_audit_tmp/ls_real_artifacts|ls_descend_artifacts|
  ls_ascend_artifacts|ls_dialectic_artifacts/*.packed.json`；
- 该目录被 `.gitignore`（第 4 行）忽略，且原夹具由 11-04/11-05 的一次性调度器实验产生，已被清理；
- 无任何脚本生产它们（全库搜索只找到消费者），所以门禁在产物清理后必然红。

## 夹具需求（从断言反推）

| 目录 | 必需属性 |
|---|---|
| ls_real_artifacts（最新） | ontology.layer_scheduler: present=True、entry_policy=ascend、shadow=True、planned_skips={both,all}；state_signals: zero.kind 合法、need_both=True |
| ls_descend_artifacts（最新） | layer_scheduler.goal.start=1、end=0、reached_end=True、policy_path ∈ {[], ['descend']} |
| ls_dialectic_artifacts（最新） | zero.kind ∈ {no_answer, off_target}；ontology cost.layers==4 且 tokens>0 |
| ls_real_artifacts | guard replay：allow_relaxed 时 planned_skips 非空 → 学习后为空 |

## 本轮尝试

- 从 outputs 现有 1262 份真实产物中筛出带 scheduler skip trace 的 11-08 包，复制建目录；
  guard_replay/enforce_loss/survey/ontology_scheduler/state_signals/zero_categories/ontology_cost 仍不满足
  （现有包无 `planned_skips` 字段、cost.layers=2、zero.kind=unclassified）。
- 结论：需要**用引擎按调度器 shadow/ascend 配置重跑生成夹具包**（原实验方式），或写夹具生成器重放。

## 探针

- 全量探针 PID 18144 于 11:03 启动，CASE route=0 已跑 18 分钟（昨日约 10 分钟），可能受 app_selftest
  阻塞进程/服务负载影响；若 1800s 超时需改安静窗口重跑。

## 剩余

1. 探针完成 → 合并/核验 → 发布门禁 probe 项。
2. 夹具生成器：用引擎 shadow/ascend 配置重跑出 4 类夹具包（或按断言重放构造）。
3. 探针结束后串行刷新 app_selftest / acceptance。
4. dsh_loop_check B/D。
5. 全绿后打标签。
