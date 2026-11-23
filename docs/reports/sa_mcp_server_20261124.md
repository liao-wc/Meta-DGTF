# SA 自己的 MCP Server（2026-11-24）

## 结论

Meta-DGTF/SA 现在可以作为 MCP server 被其他 agent 调用。

- 模块：`dgtf_super_agent/src/sa_mcp_server.py`
- 入口：`scripts/sa_mcp_server.py`
- 传输：stdio JSON-RPC 2.0
- 服务器名：`meta-dgtf-sa`

## 工具

| 工具 | 作用 |
|---|---|
| sa_status | SA 在线/反馈学习状态 |
| sa_facts | 长期事实 |
| sa_skills | 技能库 |
| sa_persona | 抖音人设/内容规则 |
| sa_quality_gate | 抖音发布前质量门禁 |
| sa_douyin_status | Browser MCP 中的创作者中心标签页 |
| sa_trust | 本机权限边界 |
| sa_browser_dom | 认领固定创作者标签并读取可见 DOM |
| sa_browser_click | 按 DOM node_id 点击 |
| sa_browser_type | 向当前 DOM 焦点输入 |
| sa_remember | 写入 SA 长期事实（domain/facts/evidence） |
| sa_journal | 读取 Self Kernel 日志 |

## 实测

- `MCPClient` initialize：通过
- tools/list：15 个工具
- sa_remember / sa_journal：实测通过
- sa_browser_dom：同一 MCP 会话内认领 + 读取可见 DOM，通过
- sa_quality_gate：Day 02 带 AI 标识版通过（score 85）
- sa_douyin_status：读取到 Browser MCP + 创作者中心标签页
- sa_trust：danger-full-access / owner

测试输出：`dgtf_memory/self/sa_mcp_test.json`

## DSH 接入

已在用户 profile 中添加（备份保留）：

`~/.dsh/profiles/desktop/cordis.patch.yml`

```yaml
- id: mcp-sa
  name: "@deepseek-ai/dsh-mcp-client"
  config:
    serverName: sa
    transport: stdio
    command: 'C:/Users/18432/AppData/Local/Programs/Python/Python313/python.exe'
    args:
      - '-m'
      - 'dgtf_super_agent.src.sa_mcp_server'
    cwd: 'D:/Meta-DGTF-道生三阶模型'
    toolCallTimeoutMs: 90000
    failOnStartupError: false
```

旧的 mcp-dgtf 条目保持注释，避免重复注册实验干扰；新的 serverName 为 `sa`。

## Resources / Prompts

- resources：sa://facts、sa://journal、sa://persona、sa://douyin/status
- prompts：douyin_content_plan

实测 MCP resources/list、resources/read、prompts/list、prompts/get 全部通过。

## API

- `GET /api/self/sa_mcp`
- 聊天：说“SA MCP / 自己的MCP”

## 下一步

- 重启 DSH 会话后确认工具直接出现在模型工具列表
- 把 Browser MCP 的 DOM 操作封装成 SA 自己的高层工具（打开创作者中心、读取作品、填写发布表单）
