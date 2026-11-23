# App 访问口令轮换记录（2026-11-24 06:1x）

- 原因：冷启动预算检查会临时启动 server，传入临时 token，server 会写 dgtf_memory/.access_token。
- 影响：主 App 的 token 文件曾被临时值覆盖。
- 修复：scripts/app_startup_budget_check.py 现在备份并在 finally 恢复原 token。
- 处理：已生成新的稳定 43 字符 token 并重启 App。
- 取新访问链接：python scripts/show_access_url.ps1 或读取 dgtf_memory/.access_token。
- DSH / Edge / 抖音 / SA MCP 不依赖该 App token，未受影响。