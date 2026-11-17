# DGTF 1:1 原生架构 · Round 8 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现。Round 8 做多样本答案 A/B 与 native_policy 安全护栏（熔断/预算/回滚）。

## 1. 多样本生产答案 A/B

选 answer_ready=true 的生产包，用原生真实 LLM 同题跑：

| 样本 | 生产答案 | 原生答案 | closure | Jaccard | 原生耗时 |
|---|---|---|---|---|---|
| 创造与秩序 | 288 字 | 1417 字 | 完整 | 0.2155 | 34.6s |
| 默认是否不可外包 | 271 字 | 617 字 | 完整 | 0.2667 | 23.5s |

- 两个样本 closure 六件套均完整；原生答案更长，但词面重叠低，说明“不是复述生产答案”。
- 这是结构/长度/闭合/耗时/重叠采样，不是人工质量评分。
- 证据：docs/reports/native_answer_ab_r8.json

## 2. native_policy 安全护栏

新增 dgtf_native/policy.py：

- 模式：off（默认）/ shadow（只记录不执行）/ takeover（只读/研究执行）。
- 资格：只读或深/研究任务；写任务、带图、dry_run、显式 engine 不劫持。
- 熔断：连续失败（默认 2 次）→ cooldown（默认 300s）→ 资格失败，自动回退原引擎。
- 成功 reset；状态写 dgtf_memory/native/policy_state.json（只含计数/时间，不含正文/密钥）。
- 环境回滚：
  - DGTF_SA_NATIVE_POLICY=off
  - DGTF_SA_NATIVE_MAX_FAILURES / DGTF_SA_NATIVE_COOLDOWN_S
  - DGTF_SA_NATIVE_STATE（状态路径）
- DGTFNativeEngine 每次执行后 record_result；oracle 在 takeover/shadow 前调用 eligible。
- App native_policy 透传沿用 Round 7。

## 3. 验证

- native 单测 13/13 + policy 单测 4/4
- native 门禁 14/14 PASS（新增 policy check）
- SA 全量单测 261/261 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（前轮）

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 质量评分 | A/B 只有结构/长度/重叠，无人工/双盲评分 |
| 默认接管 | native_policy 默认 off；未真正接管 |
| 生产 answer_ready | 样本来自旧包，生产侧质量口径不统一 |
| jump_count/1 份 state 差异 | 仍未逐包解释 |
| 护栏预算 | 只有失败熔断/cooldown，缺 token/时间/费用预算硬上限 |

目标未完成，goal 继续 active。下一轮：质量评分协议 + native 预算硬上限/自动回滚。
