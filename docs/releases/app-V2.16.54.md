# App V2.16.54（2026-11-24）

## SA 实际使用本机工具
- 新增 self_tooling.py：用 winget 安装的 jq 解析真实 JSON，用 tabulate 渲染能力表，用 humanize 格式化真实时长。
- 工具实测结果写入 journal 与 self_feedback 检查；反馈循环每轮都会跑 local_tool_task。
- 新增 GET/POST /api/self/tooling；聊天“用工具做任务/工具练习/用 jq/用 tabulate”可触发。
- Self 能力清单新增 tooling_use；工具实测 3/3 通过。

## 边界
- 只在本机执行真实命令；安装仍走隔离 Python 目录或 winget user scope。