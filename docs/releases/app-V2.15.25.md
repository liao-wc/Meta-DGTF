# App V2.15.25（2026-11-19）

## App 操作全覆盖
- 新增 app_ops 注册表：15 个真实 sheet-page + 16 个受控操作。
- 视图别名全量接入 preflight/ActionRuntime/LLM 工具。
- 受控操作白名单：备份/反馈/读取状态/缓存/签署/版本等。
- 危险路径默认拒绝；敏感操作需要参数，不盲目执行。
- 前端 _saControlExecuteAction 支持 app_operation 执行并展示结果。
- 覆盖脚本 scripts/app_ops_coverage.py 输出 1.0。
- 真实浏览器：备份恢复/联网检索库/外部投递 3 页面 + 备份列表操作 PASS。

## 验证
- SA 全量 428/428
- App 自测目标 516/0