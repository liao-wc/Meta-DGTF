# App V2.16.56（2026-11-24）

## 依赖缺口自动发现与安装
- self_tooling 新增 dependency_status / ensure_required：检查 rich/tabulate/humanize/jq/winget，缺什么自动 pip 或 winget 安装。
- 实测：发现 rich 缺失 → 自动安装到 D:\DGTF_runtime_deps\sa_packages → 重新检查 missing=[]。
- 工具实测新增 rich_render，当前 4/4 通过。
- tick 每次先补依赖再执行真实工具任务；API POST /api/self/tooling action=ensure；聊天“缺什么工具/自动补依赖”。
- Self 能力新增 dependency_autofix。

## 边界
- Python 只装隔离目录；winget 只 user scope；失败如实返回，不伪装成功。