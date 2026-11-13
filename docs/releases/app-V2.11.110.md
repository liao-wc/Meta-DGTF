# App V2.11.110 发布说明

日期：2026-11-13
主题：执行类关键词直接走 V2 主链（消除路由漂移）

## 改动

- `dgtf_app/server.py` `_unified_route_plan`：含“检查/修复/运行/执行/读取/文件/统计/分析/代码/项目/部署/测试/日志/配置/调研”等执行类关键词的任务直接判定 `v2`，不再依赖本地模型分类兜底，避免同一任务在 `local`/`v2` 间漂移。
- 版本 2.11.109 → 2.11.110，缓存串 `2.11.110-a`。

## 验证

- 路由实测：`你好→local`、`读取文件列表并统计数量→v2/workspace_task`、`检查项目代码并修复 bug→v2/exec_keyword`、`复杂调研→v2`。
- `unified_route` 套件由 FAIL（default_local）转为 PASS（0.5s）；`v2_chain`、`v2_auto_route` 均 PASS。
