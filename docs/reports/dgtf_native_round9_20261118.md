# DGTF 1:1 原生架构 · Round 9 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现。Round 9 增加质量评分协议与 native 预算硬上限/自动回滚。

## 1. 质量评分协议（确定性，不是真值）

新增 dgtf_native/quality.py：

- native 评分维度：答案出现/长度、closure 六件套、四层产物、契约 artifacts、证据数、非过程/占位、frames root_done、契约错误。
- production 包评分维度：answer/长度/answer_ready/closure/执行层数/evidence/answer_quality。
- 输出 score 0–100 + grade A/B/C/D + 逐项 checks；明确写“只评出现/完整/契约/证据/诚实，不是真值”。

批量 A/B 打分（answer_ready 生产包）：

| 样本 | 生产答案/分 | 原生答案/分 | closure | Jaccard | 原生耗时 |
|---|---|---|---|---|---|
| 创造与秩序 | 288 字 / 50 | 1123 字 / 100 | 完整 | 0.2054 | 27.8s |
| 默认是否不可外包 | 271 字 / 70 | 1144 字 / 100 | 完整 | 0.2216 | 28.6s |

★ 该评分对 native 有结构性偏好（closure/四层 artifacts 是 native 内建，生产包未必有），
不能据此宣称 native 质量更高；它只提供可复现的结构化评分协议。

## 2. 预算硬上限与自动回滚

- 运行时新增 max_wall_s（默认 180s，可 ctx.max_wall_s / native_max_wall_s 覆盖）：
  - 层前/层后检查，超时 status=blocked、error=wall_budget_exhausted，不再启新层；
- 原 Budget 仍限制 calls/tokens/rounds；超限 blocked。
- policy 熔断：连续失败 2 次 → cooldown 300s → oracle 不再选 native，自动回退原引擎；
- 成功 reset；状态文件只含计数/时间，不含正文/密钥；
- 回滚：DGTF_SA_NATIVE_POLICY=off、DGTF_SA_NATIVE_MAX_FAILURES、DGTF_SA_NATIVE_COOLDOWN_S、DGTF_SA_NATIVE_STATE。

## 3. 验证

- native 单测 15/15 PASS（新增 quality/wall）
- policy 单测 4/4 PASS
- native 门禁 15/15 PASS（新增 quality）
- SA 全量单测 263/263 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测 495/0（前轮）

## 4. 仍差

| 缺口 | 现状 |
|---|---|
| 质量评分客观性 | 自建 rubric 对 native 有结构偏好；缺人工/双盲评分 |
| 默认接管 | native_policy 默认 off；未真正接管 |
| 费用硬上限 | 只有 token/wall/calls；没有费用/API 成本硬上限 |
| 生产样例 | answer_ready 口径不统一；生产 closure 常缺 |
| jump_count/1 份 state 差异 | 仍未逐包解释 |

目标未完成，goal 继续 active。下一轮：质量评分校准/人工样本 + 费用预算硬上限。
