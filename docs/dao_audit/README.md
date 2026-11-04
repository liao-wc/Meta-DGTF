# 道审否决登记 v0

> 道审可以“否决/暂缓”一份产物，但不改写产物；记录可追溯、可解除。

## 用法

- 登记否决：python scripts/dao_veto.py --pack <packed.json 文件名> --reason "..." --by human
- 查看：python scripts/dao_veto.py --list
- 解除：python scripts/dao_veto.py --clear <veto-id>
- 道审：python scripts/dao_audit.py --latest 10 --check

## 规则

- 否决只对 docs/dao_audit/vetoes.json 中 active 且命中最近产物的记录生效；
- 当前登记表为空，因此真实产物 NO_HARD_VETO；
- v0 只否决“结构性强违规/人工明确否决”，还不能自动判断“过早 all”；
- 否决不是分数，不能用它给“道”打分。

## 语义告警（v0）

- premature_all_candidate：both 有张力、无裁决、all 无 residual/not_do 却已有 actions；
- tension_flattened_candidate：both 有张力、all 有 decision、但无 residual/not_do/裁决；
- 只告警，不自动否决；是否 veto 由人/道审决定。

## 进入自反馈/EML（v0.2）

- dgtf_engine/dgtf_v2/dao_feedback.py：把道审信号转成 EML 候选；
- 只使用引擎已支持动作键：rounds_delta / thinking_hint；
- premature_all → all 多一圈（更晚闭合）；
- tension_flattened → both 多一圈（保留张力）；
- zero_unclassified → 补可判定/三态裁决思考；
- 是否应用仍由 EML 门槛决定；行为 A/B 未做，C42 保持 partial。

## 验收

- 自测：可登记、可解除；
- 门禁：dao_audit --check；
- 未来：由 DSH 守护/人工触发，每 N 轮一次。
