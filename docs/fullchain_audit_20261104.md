# 全链路离线审计（2026-11-04）

> 目标：验证 App → packed → ontology sidecar → DGTF-Core trace → 道审语义 → 研究议程 能在同一条链上接通。

## 链路

1. 找最新 packed；
1a. 本地 8772 服务 health；
1b. 云凭证存在性（只查配置，不发请求）；
1c. App find_engine 选择；
2. App `engine_runner.write_ontology_sidecar` 写 `<pack>.ontology.json`；
3. DGTF-Core `build_trace` / `validate_pack` 读 ontology，硬违规必须 0；
4. 道审 `_semantic_signals` 检查过早 all/张力压平；
5. 研究议程 `research_agenda_check` 校验 4 条线结构；
6. sidecar 与 trace 契约字段齐全。

## 当前结果

- 全部 9 个 stage ok（本机最新产物：local/cloud/engine/app/trace/dao/agenda/contract）；
- 不启动 HTTP、不调云；
- 证据：docs/fullchain_latest.json；
- 工具：scripts/fullchain_audit.py；自测 scripts/test_fullchain_audit.py。
- 注意：本地服务 health=ready，但单次生成仍可能 110s 超时（503），这是本地模型性能边界，不是链路断。

## 边界

- 这是函数级全链路，不等于 App HTTP 全链路（后者由 App selftest 覆盖）；
- sidecar 写盘成功不代表语义正确；
- 道审语义仍只告警，不自动否。

- 新增 stage traversal_policies：检查 descend 1→0、ascend 0→1、dialectic →all 的真实 goal 证据。
