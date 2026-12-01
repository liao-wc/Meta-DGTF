# 项目清理项 3/4 处理结果

## Item 3：V2 自动策略冻结

- 运行 recompute_v2_layer_quality.py --check：
  outcomes=5657，layer_signals_v1=5650，none=7。
  diff=0，exit=0，层质量数据自洽。
- 但 layer_signals_v1 是确定性结构启发式，不是独立整跑质量。
- 解冻仍需要独立真跑 A/B 校准；本轮不修改 _V2_LAYER_QUALITY_VALIDATED。
- 结论：保持安全冻结，不把“数据自洽”当“独立校准”。

## Item 4：DSH 工具列表直证

- DSH 主进程已重启（12:59:36），desktop profile 的 mcp-sa 配置存在。
- App 侧 sa_status 调用成功，门自动验证。
- 直接工具列表验证：
  - headless profile 加 mcp-sa patch 后返回 NO_SA_TOOL / NO_MCP_TOOLS。
  - 说明 headless profile 未加载 MCP；该 patch 已在 2.16.246 回退。
  - 新建 DSH GUI 会话尝试超时/502，未拿到直接工具结果，测试会话已删除。
- 结论：DSH 主进程 + 配置 + App MCP 已验证；DSH 会话工具列表仍缺直接证据，不额外宣称已直证。

## 状态

- App 2.16.246。
- Day2/Day3 外部事项按要求暂不处理。