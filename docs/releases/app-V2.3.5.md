# App V2.3.5 发布说明（2026-11-05）

> 类型：PATCH（统一读数台 / 帧路线可见 / 入口切换）。引擎 V2.3.1 不变。

## 1. 统一读数台
- 新增 `GET /api/outputs/<name>/readout`，schema `dgtf.readout.v1`；
- 13 类读数：route/process/quality/tension/zero/cost/provenance/evidence/feedback/budget/timeline/diagnostics/dgtf（ontology 可选第 14 类）；
- 每项 key/label/value/source，空值显示 —；
- App 产物卡新增折叠读数台与「下载读数 JSON」。

## 2. 路线可见
- 产物卡显示 dialectic 入口、入口切换、policy 帧 push/return 与最大深度；
- route 类包含 executed/traversed/前缀完成/到达终点。

## 3. 负能力与诊断
- dgtf 类显示 0 分类/完整度、未消解张力/保持率、整合模式、生成事件、可证伪、道审状态；
- diagnostics 类显示核心审计、坏 JSON、修复、熔断、输入 sanity、锚点告警。

## 4. 验证
- App selftest 481/0；
- 保真门禁 141/141；
- live readout API：200、13 类；
- 版本一致性通过。

## 5. 边界
- 读数是可追溯投影，不是道本身；
- 负能力读数为 shadow 启发式，不是质量评分；
- 未在浏览器逐项点验；
- 真云完整跳转/返回与语义盲评仍未完成。
