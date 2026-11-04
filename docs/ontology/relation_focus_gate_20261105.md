# 关系聚焦门（2026-11-05）

盲评 A/B 的共同形态：题目问“如何理解创造与秩序的关系”，
但正式答案以 `子问题1：…` 开头，是子问题清单，不是关系综合答案。

## 新增
`answer_gates.relation_focus`：
- 题目含 `关系|如何理解|本质`；
- 答案以 `子问题N：` 开头；
- 判定 `blocked`，理由：`答案是子问题清单，不是关系综合答案`。

`evaluate` 纳入 `focus`：
- focus blocked ⇒ 总 verdict blocked；
- `should_block` 为 true；
- 引擎 `output.answer_gates.block=true` 时会把 ready 降级。

## 验证
用 A/B 产物离线回放：
- A：blocked；
- B：blocked；
- 两者都不能再 ready。

## 边界
- 只抓“子问题清单”形态，不判语义对错；
- 不解决如何生成综合答案；
- 只是阻止未综合答案冒充 ready。

证据：scripts/test_relation_focus_gate.py。
