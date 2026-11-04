# 全链路离线审计（2026-11-04）

> 目标：验证 App → packed → ontology sidecar → DGTF-Core trace → 道审语义 → 研究议程 能在同一条链上接通。

## 链路

1. 找最新 packed；
2. App `engine_runner.write_ontology_sidecar` 写 `<pack>.ontology.json`；
3. DGTF-Core `build_trace` / `validate_pack` 读 ontology，硬违规必须 0；
4. 道审 `_semantic_signals` 检查过早 all/张力压平；
5. 研究议程 `research_agenda_check` 校验 4 条线结构；
6. sidecar 与 trace 契约字段齐全。

## 当前结果

- 全部 6 个 stage ok（本机最新产物）；
- 不启动 HTTP、不调云；
- 证据：docs/fullchain_latest.json；
- 工具：scripts/fullchain_audit.py；自测 scripts/test_fullchain_audit.py。

## 边界

- 这是函数级全链路，不等于 App HTTP 全链路（后者由 App selftest 覆盖）；
- sidecar 写盘成功不代表语义正确；
- 道审语义仍只告警，不自动否。
