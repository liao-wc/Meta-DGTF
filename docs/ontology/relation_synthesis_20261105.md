# 关系综合候选（2026-11-05）

## 新增
`relation_synthesis.synthesize`：
- 从题面抽两个关系项（如 创造 / 秩序）；
- 从候选中找同时含两项且有关系谓词的句子；
- 选一条作为 `tentative` 关系综合候选；
- 附反例条件；
- 明确 `不改变 answer_ready`。

## 产物
- packed：`relation_synthesis`；
- md：`## 关系综合候选（未确认，不改变 ready）`。

## 验证
用 A 产物回放：
- status=tentative；
- answer 含“创造”“秩序”；
- 反例条件已写。

## 边界
- 只是候选，不是原生综合；
- 不改变 ready；
- 不取代关系聚焦门（子问题清单仍 blocked）；
- 仍需人确认。

证据：docs/relation_synthesis_latest.json。
