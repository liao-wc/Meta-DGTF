# Meta-DGTF App V2.16.242

## DSH MCP 门自动验证

- 已批准 DSH 重启后，autopilot 每600s 检测主 DSH 进程是否重启。
- 新主进程 + sa_status 成功 → 写 verified 回执，自动关闭高风险门。
- 新增 action=dsh_gate 手动验收。
