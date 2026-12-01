# Meta-DGTF App V2.16.252

## 修正 DSH MCP 门验证口径

- 配置+主进程不再直接算 verified。
- 必须存在 dsh_sa_tool_proof.json（真实 sa_status 工具调用回执）才允许 done。
- 否则 status=config_verified_tool_unproven，next_actions=config_verified_tool_missing。
