# DGTF 本体映射 v0.1（Phase 0）

> 原框架是宪章；本目录只是**翻译与审计层**，不替换原框架。

## 已落地

- `dgtf_engine/dgtf_v2/charter.py`：符号→工程状态、8 条宪章规则、charter hash（只读）；
- `dgtf_engine/dgtf_v2/ontology.py`：把 packed 翻译成 zero/tension/integration/generativity/falsifiability/traversal/dao 读数；
- `scripts/ontology_report.py`：批量生成 `docs/ontology/latest.json`；
- DGTF-Core trace 已带 `ontology` 块（引擎 packed 产物尚未内嵌，当前由 formal trace 附加）；
- `scripts/test_ontology.py`：宪章/字段/道审禁止打分等自测。

## 状态驱动选层

- 四层按状态选择，不再固定全跑；设计与测试见 state_driven_layers_v1.md；
- 选层尚未接入引擎默认 route（C41 refuted）。

## 关键约束

- 0 不是失败：分成 honest_unknown / budget_truncation / process_failure / unclassified；
- & 只记录保留的张力计数，不奖励“消解干净”；
- all 区分 closure_candidate 与 reconstruction；
- 道审固定 pending_human，**没有 dao_score**；
- v0.1 只告警，不阻断推理。

## Phase 1 shadow 读数（已记录，不参与默认评分）

- zero_integrity：honest_unknown_n / n_events / integrity_ratio（None 不补分）；
- tension_preservation：unresolved_kept / adjudications / preservation_ratio；
- integration_gain：**固定 None + gain_measured=false**（未测不补分）；
- generativity：events_total（probes+threads+meta）；
- 全部标 ratio_kind=heuristic_shadow_not_quality_score。

## 尚未落地

- 三种 traversal policy（descend/ascend/dialectic）尚未进入引擎；当前全部产物为 legacy_common；
- 负能力指标仍只在 shadow 报告，不参与默认评分；
- 道审 v0 已可硬否**结构性违规**（dao_score/charter 不一致），并提供人工否决登记；语义告警可检测 premature_all/tension_flattened，但**不自动否决**（C36 refuted）。

## 验收（Phase 0）

- 每个符号都有工程对象；
- 每条读数都标“计数/候选/ pending”，不冒充真理或道；
- 产物可离线复算，零云。
