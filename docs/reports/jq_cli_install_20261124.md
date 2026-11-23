# jq CLI 安装记录（2026-11-24）

- 之前只有 Python jq 模块，命令行 `jq` 缺失。
- 下载 jq 1.8.1 Windows amd64 到 `D:\DGTF_runtime_deps\bin\jq.exe`。
- 验证：`jq --version` → `jq-1.8.1`。
- 已把 `D:\DGTF_runtime_deps\bin` 加入用户 PATH。
- 能力审计新增 `jq:cli`，42/42 通过。
