# 新目标第12轮：DSH 工具直证与门口径纠正

## 直接证据

- 解码当前 DSH GUI 会话 zstd 首帧系统提示。
- 工具列表只有 harness 工具，无 sa_status / MCP 命名空间。
- headless profile 也未加载 MCP（NO_SA_TOOL / NO_MCP_TOOLS）。
- 新建 GUI 会话因 rpc_busy 返回 502，未能取得新会话工具列表。

## 修正

- 修改 next_actions：只有回执 ok=true/status=verified/direct_tool_proof=true 才 done。
- verify_sa_mcp_gate 只在 dsh_sa_tool_proof.json 存在且 ok=true/tool=sa_status 时 verified。
- 当前回执：config_verified_tool_unproven。
- next_actions：config_verified_tool_missing，owner=sa。
- App 2.16.253。

## 结论

- 不再用“配置+主进程”冒充工具列表直证。
- 项目覆盖 dsh_mcp 仍为缺口（13/14）。
- 需要新会话工具直证或修复 DSH profile/session 加载路径。