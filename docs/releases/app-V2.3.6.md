# App V2.3.6 发布说明（2026-11-05）

> 类型：PATCH（读数台筛选 + timeline/诊断分类同步）。引擎 V2.3.1 不变。

## 1. 读数台筛选
- 读数台新增筛选框；
- 按读数标签/值/来源过滤；
- 无命中分类自动隐藏；
- 与下载读数 JSON、route/frame 显示兼容。

## 2. 读数分类
- 13 类：route/process/quality/tension/zero/cost/provenance/evidence/feedback/budget/timeline/diagnostics/dgtf（ontology 可选第 14 类）；
- timeline 显示最近 run/executed/add/skip/jump/frame 事件。

## 3. 验证
- App selftest 481/0；
- 保真门禁 141/141；
- live readout API 200/13 类；
- 版本一致性通过。

## 4. 边界
- 读数是可追溯投影，不是道本身；
- 未在浏览器逐项点验筛选视觉；
- 真云完整跳转/返回与语义盲评仍未完成。
