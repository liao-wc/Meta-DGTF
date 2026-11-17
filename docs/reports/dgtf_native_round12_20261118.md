# DGTF 1:1 原生架构 · Round 12 进展（2026-11-18）

目标：完整 DGTF 三平面 1:1 实现；完成后进入 Super Agent/App 性能与动态调优。

## 1. 外部证据面接入（可选）

- 新增 dgtf_native/evidence.py：调用 dgtf_super_agent.src.web_search 官方搜索（DeepSeek Search API），
  返回 title/url/claim/date/status，不抛异常。
- Native runtime 接收 evidence，注入每层 prompt：
  “外部证据（只作参考，须引用 URL/日期；无证据不得编造）”。
- DGTFNativeEngine 支持 native_retrieval/native_retrieval_n：
  - 仅在显式开启时检索；无 key/失败返回空证据，不阻塞；
  - 结果写入 native_evidence 并进入 arch.native。
- App /api/super_agent/unified/run 透传 native_retrieval / native_retrieval_n。

## 2. 真实外部证据运行

问题：2026年11月中国人工智能+行动重点应用场景有哪些？

- 官方搜索 status=ok，3 条证据（央视新闻/央视网/中国政府网，date 2026-11-10/11）。
- Native 真实 LLM：status=done，answer 1088 字，closure 六件套完整，5 步，32.0s，cost ¥0.0365。
- 证据：docs/reports/native_live_evidence_r12.json

这说明 native 不只是读 prompt，能够吃外部证据完成四层闭环。

## 3. 验证

- native 单测 19/19 PASS（新增 evidence prompt 注入）
- native 门禁 17/17 PASS（新增 evidence check）
- SA 全量单测 267/267 PASS（skipped=1）
- fast_gate 37/37 PASS
- 纯对话 golden 32/32 逐字 PASS
- App 自测重启后复验

## 4. 与目标新表述的关系

- 1:1 复刻仍差：默认接管、人工/双盲质量标签、生产 answer_ready 口径、jump_count/1 份 state 差异。
- 外部证据已可选；尚未默认开启（避免无 key/网络环境阻塞）。
- 性能/动态调优尚未开始；当前 native 一次 32s/¥0.0365，是后续舰队化调优的基线。

## 5. 仍差

| 缺口 | 现状 |
|---|---|
| 默认接管 | native_policy 默认 off |
| 人工/双盲质量 | 只有 rubric 校准，无人工标签 |
| 证据默认化 | native_retrieval 默认关，需按任务/网络策略启用 |
| 生产样例 | answer_ready/closure 口径不统一 |
| jump_count/1 份 state | 未逐包解释 |
| 性能调优 | 尚未开始 |

目标未完成，goal 继续 active。下一轮：native_retrieval 默认策略 + 质量双盲/模型评审 + 性能基线采样。
