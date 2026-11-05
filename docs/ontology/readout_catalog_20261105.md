# App 统一读数台（2026-11-05）

## 目的
把 packed 中可展示、可追溯、需要留痕的读数分类映射到 App，避免读数散落。

## 分类
| 分类 | 内容 | 来源 |
|---|---|---|
| route | 入口 policy、dialectic 入口、起点/终点、traversed/executed、入口前缀完成、到达终点、状态增加层、policy 跳转、入口切换、帧 push/return/深度 | layer_scheduler |
| process | 四层标准、各层圈数/标准/事实 | process_ledger |
| quality | answer_ready、answer_quality、降级原因、coverage、verified | quality |
| tension | both 线头、悬置、裁决、残余风险 | both_argument/all_closure |
| zero | 0/1 契约、可判定性审计、未证项 | contracts/audit |
| cost | tokens、calls、墙钟、联网 | packed |
| provenance | 引擎、模型、问题、题型、提交 | packed/provenance |
| evidence | 历史回声、锚点、知识回声、参考记忆 | recall/echo/anchor |
| feedback | 自反馈信号、EML 候选、LLM 反馈、动作 | self_feedback/actions |
| budget | 预算/用量/停止原因 | budget |
| timeline | 最近事件时间线（run/executed/add/skip/jump/frame） | layer_scheduler.trace |
| diagnostics | 核心审计、未做清单、LLM 坏 JSON/修复/熔断、输入 sanity、锚点告警 | packed.diagnostics |
| readings | 读数总表 | readings_table |
| dgtf | 0 分类/0 完整度、未消解张力/保持率、整合模式、生成事件、可证伪、道审状态 | dgtf_v2.ontology |
| ontology | dgtf_ontology 读数（可选） | dgtf_ontology |

## 接口
- `GET /api/outputs/<name>/readout` → `{name, readout}`；
- `readout.schema = dgtf.readout.v1`；
- 每项含 `key/label/value/source`；
- 空值显示 `—`，不伪造。

## App
- 产物卡新增「📊 统一读数台」折叠区；
- 显示分类、读数、来源；
- 保留原过程账本与路线行；
- 提供「下载读数 JSON」按钮（同源 readout 响应）。

## 边界
- 读数是投影，不是道本身；
- 读数多不等于语义正确；
- 未在浏览器逐项点验。

证据：scripts/test_readout_catalog.py。

## HTTP 实测
- mock App server 8799；
- GET /api/outputs/<name>/readout 返回 200；
- 14 类；route 含 executed/policy_frames；含 timeline/evidence/feedback/budget/diagnostics/dgtf 负能力读数；ontology 固定入列。

## 版本入口
- 侧边栏底部「进入新版本」；
- GET /api/app/version；
- live 证据：docs/app_version_entry_live_latest.json。

## 读数台页面
- GET /api/readout/latest：自动选最近有 executed_layers 的产物；
- 读数台打开时显示 14 类；
- live 证据：docs/dashboard_readout_live_latest.json。
