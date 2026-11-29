# 混合文件任务与自动改派（Round 87，2026-11-29）

## 分工
```text
local 臂     executor：写入 tmp/hybrid_file_task.txt
MCP 臂       executor：desktop_run Get-Content 读出文件
deterministic reviewer：本地内容 == MCP 内容
cloud 臂     reviewer：deepseek-chat 独立判断一致
```

## 正常路径
```text
task_id：hb-81302b8f70
det=match，cloud=match，reassigned=false
cloud_tokens：172
```

## 自动改派
```text
强制 MCP 执行臂失败（--fail-mcp）：
  RuntimeError: forced_mcp_failure
  → local 直接回读同一文件并标记 reassigned_from=mcp
  → det=match，cloud=match，reassigned=true
  → 任务仍 done，不因单臂故障整体失败

task_id：hb-7ae12fe188
cloud_tokens：203
```

## 套件
```text
mcp_acceptance_suite 新增 hybrid_file：
  quick 每次验证文件写读 + 双复核

hybrid_shared_task 仍保留桌面类任务。
```