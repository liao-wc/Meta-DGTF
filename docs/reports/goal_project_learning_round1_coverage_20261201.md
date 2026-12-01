# 新目标第1轮：项目全域学习覆盖基线

## 覆盖清单

- 14 个域：passed=13，total=14，coverage=0.929。
- 通过：app_health、execution_backends(12/12)、autopilot、pending_queue=0、external_gates、self_learning、self_feedback、self_iteration、engine、scripts、docs、artifacts、ui_api。
- 缺口：dsh_mcp 直证。

## 证据

- engine py=210。
- scripts py=965。
- docs md=2748。
- packed=246，md=1578。
- DSH config_mcp_sa=true，verified_marker=true，direct_tool_proof=false。

## DSH 直证尝试

- headless 加 mcp-sa patch：返回 NO_SA_TOOL / NO_MCP_TOOLS。
- 显式 headless patch 日志：工具列表只有 harness 工具，没有 MCP 命名空间。
- 说明 headless profile 未加载 mcp-client；GUI desktop profile 配置存在但仍缺会话内直证。

## 结论

- 全域覆盖基线建立；唯一明确缺口是 DSH 工具直证。
- 不把配置/进程存在当成工具列表直证。