# App V2.10.71（2026-11-11，PATCH · DSH 内嵌架构）

## 主题

App 2.10.70 → 2.10.71：DSH 内嵌 Super Agent、代码门 UI、worker 热替换、active 路由修复。

## 改动

- DSH 配置嵌入 Super Agent 配置页（模型/推理/联网/权限/巡检间隔）。
- DSH 作为 Super Agent 执行器：接管开关、任务转发、状态可见。
- Super Agent 架构卡：控制面、执行器、守护、代码门、记忆。
- Super Agent 目标执行会话内嵌 DSH 执行器最近会话。
- 代码门 API/UI：pending/applied 显示、应用补丁、编译+单测门禁。
- mission/queue worker 源码版本 sidecar：代码更新后自动替换旧 worker。
- SA EML active 路由修复：过滤层路由、类别先验、active 基线重置。
- 确定性目标轮次：App 版本检查、守护/代码门单测，不调用模型。
- 目标结果 plan 动作即时关闭；自动应用 pending 代码补丁。

## 验证

- App 全量验收：PASS
- 版本检查：PASS
- DSH 配置内嵌/保存：PASS
- DSH 会话内嵌：PASS
- 代码门应用补丁：PASS
- worker 热替换：PASS
- 目标 deterministic：PASS
- 固定浏览器复用：PASS
- 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
