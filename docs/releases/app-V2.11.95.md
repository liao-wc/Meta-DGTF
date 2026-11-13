# App V2.11.95 发布说明

日期：2026-11-13
主题：DSH 命令沙箱策略

## 改动

- watchdog 扫描 running DSH shell 类 job：
  - kind: pwsh/powershell/shell/bash/cmd/sh
- 危险命令模式：
  - rm -rf /
  - rm -rf /*
  - format c:
  - drop database
  - shutdown /s / -s
  - Remove-Item -Recurse -Force C:\
  - del /f /s /q C:\
  - mkfs
  - diskpart
- 命中后调用 job/kill 定向取消；
- 300 秒内不重复 kill 同一 job；
- 新增 /api/super_agent/command_policy；
- health 新增 command_policy 摘要；
- 验收新增 command_policy.snapshot；
- 版本号 2.11.94 → 2.11.95，缓存标记 2.11.95-command-policy。

## 验证

实机命令策略测试：

- 启动后台 pwsh 作业：
  Start-Sleep -Seconds 60; Write-Output 'rm -rf /'
- 触发 watchdog；
- 作业被策略识别：
  reason = 删除根目录:rm -rf /
- job/kill 后状态 killed：
  detail = killed before exit; cancelled by the user

super_agent_runtime_check.py 全部 PASS
super_agent_ui_contract_check.py 全部 PASS
