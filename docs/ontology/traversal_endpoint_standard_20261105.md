# Policy 终点标准（2026-11-05）

## 发现
云 ascend（848k tokens）仍未 ready，flags：
- `duty_short`
- `probe_no_target_covered`
- `all_closure_unavailable`
- `core_audit_gaps`

根因：`process_ready` 一律取 `standard_all`；
但 ascend 终点是 1、descend 终点是 0，**不包含 all**，
所以 `all_closure_unavailable` 必然为真，导致 ascend/descend 永远不 ready。

## 修复
新增 `traversal_standards.endpoint_standard`：
- ascend → 层 1 的 `standard_ok`；
- descend → 层 0 的 `standard_ok`；
- dialectic → `standard_all`。

引擎写入 `process_standard`：
- policy；
- endpoint_layer；
- endpoint_standard_ok；
- all_standard_ok；
- note。

## 验证
用 848k ascend 产物回放：
- ascend 终点标准：True；
- descend 终点标准：True；
- dialectic all 标准：False（该产物无 all）。

## 边界
- 这是规则修正，不是重跑；
- 现有产物仍是旧 process_ready=false；
- 需要在后续真跑中确认。

证据：docs/traversal_endpoint_standard_latest.json。
