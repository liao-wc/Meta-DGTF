# App V2.11.274 发布说明

日期：2026-11-16
主题：统一后端调度层 + DeepSeek 网页版 + WorkBuddy 双接入

## 为什么

主输入框的 Super Agent 模式此前走 `/api/super_agent/unified/run`，最终交给 DSH，
**不经过任何调度层**。后端选择散在两处 if/else（`autonomy.choose_executor()` 八种
executor、`executor_port.pick()` 六种实现），各有一套优先级；新增后端必须改两处，
还容易出现"上游选了 A、下游实际跑 B"。

同时 DSH 与远端 API 都余额不足。网页版和 WorkBuddy 此前没有运行时接入路径。

## 调度层

`backend_dispatch.py`：

- `BackendPort`：后端只声明能力、成本、可用性，自己跑自己的活，不参与决策；
- `BackendRegistry`：**唯一**注册表，注册一次，不再两处改；
- `plan()`：**纯函数**，不执行、不碰 IO。按能力匹配（chat/tools/hybrid），
  成本从低到高（零成本 → 本地 → 外部 → 付费），过滤不可用后端，产出
  `chain`（首选 + 降级候选）与 `reasons`；
- `dispatch()`：按 chain 逐条试跑，成功即止，失败降级，全程 `emit` 留痕。

显式 `backend` 指定只会跑那一个，**不偷偷降级**，保证用户要确定性时不被换后端。
`dry_run=true` 只跑 `dry`，演练后端默认不可用 —— 否则它会用一句"演练：…"制造**假成功**。

## 两个新后端

**DeepSeek 网页版** (`deepseek_web`)：通过 WorkBuddy browser-mcp 的 32 个工具驱动
用户已登录的 Edge Default profile。三个关键点：

1. `browser_id` 在不同 MCP 连接里编号不同（agent 侧是 2、独立进程是 1），
   只能按 `type=extension` / `family=edge` / `profile` **动态发现**；
2. 优先复用用户已打开的 chat.deepseek.com 标签，没有才新建，用完 `tabs_finalize` 释放；
3. DOM 快照把消息和 UI 文案混在一起，只能按"发送文本之后的增量"提取，
   且必须用 `rfind` 取**最后一次**出现，否则同一问题问两次会把整段历史当答案。

不读被 Edge 独占的 Cookies 文件（复制会 PermissionError），也不需要导出凭据。

**WorkBuddy 双接入**：

- `workbuddy_chat`：`codebuddy -p --output-format json` 非交互对话；
- `workbuddy_tools`：同一入口加 `--mcp-config` / `--allowedTools` / 权限模式，
  作为工具与 Connector 池。

当前 CLI **未登录**（`Authentication required. Please use /login`），因此两后端
在 `run()` 里明确报错、由调度层留痕降级，绝不静默失败。登录后自动可用。

## 接线

`/api/super_agent/unified/run` 加调度层前置分支，同步返回已完成的 run 结构
（`status/final/backend/attempts/plan`），前端现有轮询逻辑看到 `status=done` 即停；
`dispatch=false` 可回退旧 DSH 主链。前端 Super Agent 模式默认 `dispatch:true`。

## 判据

- SA 套件 196/196；调度判据 14/14、后端判据 10/10；
- 真连网页版：2.8s 回 `CLEAN_OK`，`final` 精确匹配、无历史串味；
- App 主链界面侧 7/7：自动调度选中 deepseek_web、显式后端、演练只跑 dry、
  危险命令拒绝且留痕、状态接口可读；
- `fast_gate` 32/0。

## 边界

- WorkBuddy 真连待用户执行 `codebuddy /login`；
- 网页版依赖已登录会话和页面结构，改版会让选择器失效（有留痕、会降级）；
- 网页等待上限 45s，必须低于 App HTTP 客户端超时，否则线程会泄漏占住标签页；
- 主链同步等待后端返回，慢后端会拖长请求（网页版实测 2–3s）。
