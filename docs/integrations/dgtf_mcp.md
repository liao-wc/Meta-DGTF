# DGTF MCP 接入

## 状态

- MCP server: `scripts/dgtf_mcp_server.py`
- 协议: MCP stdio / JSON-RPC 2.0
- 工具:
  - `mcp__dgtf__dgtf_verify`
  - `mcp__dgtf__dgtf_engine`
  - `mcp__dgtf__dgtf_memory_recall`
  - `mcp__dgtf__dgtf_memory_remember`
- DSH 插件: `@deepseek-ai/dsh-mcp-client@0.2.2-rc.1`（兼容 dsh 0.2.2-rc.1）

## DSH profile 配置

已写入 `~/.dsh/profiles/desktop/cordis.patch.yml`：

```yaml
- id: mcp-dgtf
  name: "@deepseek-ai/dsh-mcp-client"
  config:
    serverName: dgtf
    transport: stdio
    command: 'C:/Users/18432/AppData/Local/Programs/Python/Python313/python.exe'
    args:
      - 'C:/Meta-DGTF-道生三阶模型/scripts/dgtf_mcp_server.py'
    cwd: 'C:/Meta-DGTF-道生三阶模型'
    toolCallTimeoutMs: 90000
    failOnStartupError: false
```

## 验证

- MCP server 已完成 initialize / tools/list / tools/call 握手测试。
- 回包工具名:
  - `dgtf_verify`
  - `dgtf_engine`
  - `dgtf_memory_recall`
  - `dgtf_memory_remember`
- DSH 原生工具名会带前缀：`mcp__dgtf__<tool>`。
- 配置需 DSH 重启后生效；当前会话不会热加载工具表。

## 回滚

安装前已备份：

- `~/.dsh/profiles/desktop/package.json.dgtf-mcp-<时间>.bak`
- `~/.dsh/profiles/desktop/cordis.patch.yml.dgtf-mcp-<时间>.bak`

移除方式：

```text
dsh plugin --profile desktop remove @deepseek-ai/dsh-mcp-client
删除 cordis.patch.yml 中 mcp-dgtf 条目
```
