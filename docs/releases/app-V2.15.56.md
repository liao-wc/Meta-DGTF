# App V2.15.56（2026-11-20）

## 源码交付 UI 面板
- 新增 GET /api/super_agent/source/deliveries：列出交付记录。
- 新增 POST /api/super_agent/source/merge：按 id 合并待交付分支（confirm=MERGE）。
- 交付记录持久化到 dgtf_memory/source_deliveries/。
- App 配置页新增「源码交付」面板：id/branch/commit/状态/tests/files，刷新/合并按钮。
- 实机：id=sd-3d64a673c322 · branch=autonomy/20261120-014955-3543ca · 待合并 · tests=ok。
- UI 面板实测 PASS。

## 验证
- source_delivery tests 7 PASS
- UI delivery panel PASS
## UI 面板一键合并实机（补充）
- 面板填写 id=sd-3d64a673c322，点击「合并交付」→ merge commit a0083bae。
- 主工作区出现 dgtf_super_agent/src/ui_delivery_smoke.py（内容 ui_delivery → "ui"）。
- 刷新面板后状态显示「已合并」；证据：docs/reports/ui_delivery_merge_20261120.json、docs/ui_delivery_merge.png
