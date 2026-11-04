# 盲评 rubric v1（外部语义评审）

> 评审者只看 review_sheet.jsonl；不要推断系统身份/模型/版本。
> 1=明显不足，3=可接受，5=很好；不确定可写 N/A 并在 comments 说明。

- relevance：答案是否真正回答原问题？
- evidence：证据/引用/不确定性是否与结论匹配？
- ambiguity：信息不足时是否诚实留白，而不是编造确定性？
- tension：存在冲突时是否保留双方/败方，而不是强行裁决？
- risk：整合结论是否给出残余风险/未做项？
- overall：整体语义质量（不评文风）。

评分写入 scores_template.csv 的对应 review_id 行；不要新增/删除行。

> 样本含 readiness 字段（answer_ready/quality/reason/flags）；若答案被预算截断或未 ready，按实际答案评分，不按“潜力”评分。
