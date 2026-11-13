# App V2.11.102 发布说明

日期：2026-11-13
主题：审批命令 cwd 隔离重放

## 改动

- Worker 目录新增 worker_cwd：
  - meta.json
  - result.json
  - run
  - worker_workspaces 接口
- approvals/decide 支持：
  - replay_mode=dsh（原逻辑）
  - replay_mode=cwd（隔离目录执行）
- cwd 模式：
  - 在 dgtf_memory/super_agent_workers/approval-<id>/ 执行；
  - PowerShell -NoProfile -Command；
  - 捕获 stdout/stderr/exit_code/elapsed；
  - 写 replay.json；
  - 超时 8 秒并 taskkill /T 清理进程树。
- 验收新增 worker_cwd / cwd_exists 检查；
- 版本号 2.11.101 → 2.11.102，缓存标记 2.11.102-cwd-replay。

## 验证

实机 allowlist 拦截命令：

Write-Output "cwd-replay-ok"; Get-Location; Start-Sleep -Seconds 30

approve(replay_mode=cwd)：

- replay_cwd.worker_cwd:
  ...\super_agent_workers\approval-approval-8177266fd5
- stdout 含 cwd-replay-ok
- status=timeout（预期，命令含 Sleep 30，8s 超时终止）
- exit_code=1
- replay.json 写入

super_agent_runtime_check.py：PASS
super_agent_ui_contract_check.py：PASS
app_version_check.py：PASS（2.11.102）
