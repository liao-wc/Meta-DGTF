# SA 对 App 操作全覆盖（第一版）

日期：2026-11-19

## 目标
让 SA 通过对话覆盖 App 真实页面与受控操作，而不是只认一个「打开SA面板」。

## 分层
参考 Agent tool 工程实践：
- Tool Registry：声明工具、路径、风险、参数 schema
- Candidate Builder：按意图裁剪候选集，避免工具多后误选
- Model：只在候选集里选
- Guardrail：执行前校验白名单/必填参数/路径
- Trace：每个动作进 ActionRuntime trace

## 页面覆盖
脚本 scripts/app_ops_coverage.py 对照 index.html 的 .sheet-page：

```text
sheet_pages = 15
views      = 15
coverage   = 1.0
missing    = []
```

覆盖页面：
- Super Agent 面板 / 配置 / 反馈
- 历史对话 / 产物库 / 本地资料库 / 联网检索库
- 外部验证 / 人类签署 / 备份恢复 / 外部投递
- 读数台 / 最近跑过 / 高级参数 / 参数分组

## 受控操作
注册 16 个操作，含：
- 刷新 App
- 回到主对话
- 创建/列表/校验备份
- 提交 SA 反馈
- 读取状态/健康/仪表盘/会话/产物
- LLM 缓存统计/清空
- 待签署列表
- App 版本 / SA 缓存

读取类只允许 GET 白名单路径；写操作有风险等级和必填参数校验；模型不能自造 URL。

## 前端执行
_saControlExecuteAction 新增：
- close_sheet
- app_operation：按注册表 path/method 调 App API，结果写状态条

所有 open_sheet 目标都已通过注册表枚举，前端 openSheet 可打开。

## 验证
- test_app_ops 6/6
- 覆盖脚本 1.0
- 运行时时序：rule -> app_operation / open_sheet -> trace

## 引用/参考
- Smart Tool Registry（Bayesian selection / performance tracking / fallback）：
  https://github.com/xiaoconstantine/dspy-go/blob/839d63ffbf41b68321e0baec7b7792a83160945b/pkg/tools/README.md
- Tool Registry / Candidate Builder / Guardrail / Trace 分层：
  https://cloud.tencent.cn/developer/article/2742614
- Anthropic: Building effective agents（工具/ACI/可观测）：
  https://www.anthropic.com/research/building-effective-agents

## 边界
- 页面覆盖 100%，但页面内所有按钮尚未逐一代码化成 operation。
- 高风险操作（恢复备份、签署、关停）仍需确认策略，未开放给 LLM 直接执行。
- app_operation 执行结果目前显示在状态条，尚未做结构化结果面板。
## 第二轮扩展（App 2.15.26）
- 受控操作 16 → 20：
  - backup_restore（高风险，confirm）
  - signoff_sign（高风险，confirm）
  - app_restart（高风险，confirm）
  - app_update_check（只读）
- ActionRuntime 高风险动作返回 confirm=true / risk=critical。
- 前端 window.confirm 二次确认；取消写 ack approved=false。
- ack 支持 approved；trace 保留审批结果。
- 普通 run 新增 route_trace_id，路由候选先落盘再 dispatch。

最新覆盖：
```text
views            15/15
operations       20
ops_schema       20/20
UI all views     15/15
```
## 第三轮（App 2.15.27）
- 受控操作 20 → 29：新增读数/日志/指标/后端/技能/调度/投递渠道/队列/DSH状态。
- 高风险审批从 window.confirm 升级为独立弹层：
  - 审批人、角色（owner/operator）、原因
  - 批准执行 / 拒绝
  - trace.approvals + ack approved
  - 非 owner/operator 拒绝
- 结构化结果面板：App 操作结果显示 JSON，不再只写状态条。
- 审批 UI E2E：modal 显示 → 填写 → 批准 → 关闭 → trace.approvals 写入。

最新覆盖：
```text
views          15/15
operations     29
ops_schema     29/29
UI all views   15/15
```