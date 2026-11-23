# SA 自迭代循环（2026-11-24）

`self_cycle.run(light=True)`：

1. 能力审计（35 项）
2. 生成 next_actions
3. 写入长期事实
4. 追加 Self Kernel journal
5. 可选 consolidate 记忆摘要

入口：

- API：POST /api/self/self_cycle
- 聊天：“自迭代 / 跑一轮”
- MCP：sa_self_cycle

实测：

- 审计 100/100
- 写入 3 条事实
- 生成 4 个下一步动作
