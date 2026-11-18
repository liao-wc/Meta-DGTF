# 工作区收敛记录（P1-11，2026-11-19）

## 原则
1. 功能代码、测试、文档按批次提交。
2. 运行时账本/证据按需保留为 dirty，不混入功能提交。
3. 不误删用户运行数据。

## 已提交（功能）
- P0/P1/P2 批次：1c51e5f1
- 计划：a46f8d0e
- App 2.15.15 发布说明与证据
- 浏览器 E2E 证据
- App 自测证据

## 保留为运行时/历史数据（不提交）
- docs/human_signoff_pending/* / signed/*
- docs/human_signoff_ledger.json
- docs/external_*_latest.json
- docs/app_audit_latest.json / outputs_audit_latest.json
- docs/v2_tests_latest.json / fast_gate_latest.json / file_integrity_latest.json
- dgtf_memory/*（含 EML、反馈、备份）
- logs/*

## 历史脏文件
仓库存在大量 2026-11-16 之前的未提交变更（selftest/native/llm 等），
不属于本轮 P0/P1/P2；不做批量回滚，避免破坏已有运行态。

## 结论
- 本轮功能提交可追溯。
- 工作区剩余 dirty 项已分类；不再让功能改动混在运行时证据里。
- 后续如需完全干净，需要逐项 review 历史 dirty 文件后单独提交。
