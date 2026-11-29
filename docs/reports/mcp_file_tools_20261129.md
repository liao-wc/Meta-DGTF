# MCP 工作区文件读写（2026-11-29）

## 新增工具

```text
sa_file_read(path, max_chars)
sa_file_write(path, content, append)

全部把路径规范到工作区内；越界直接拒绝。
```

## 验收结果

```text
ok：true
write：ok，tmp/mcp_file_test.txt，20 bytes
read：ok，chars=20，text=MCP_FILE_OK_20261129
traversal_denied：true
traversal_error：ValueError: path_outside_workspace
```

## 意义
```text
MCP 外部客户端现在可以读写 SA 工作区文件，
且不能越权访问工作区外路径。
```

## 证据

scripts/mcp_file_acceptance.py
docs/reports/mcp_file_acceptance_20261129.json