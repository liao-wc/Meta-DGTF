# App V2.11.97 发布说明

日期：2026-11-13
主题：可配置命令沙箱策略（blocklist / allowlist）

## 改动

- 新增 command_policy.json：
  - mode=blocklist/allowlist
  - block_patterns 自定义危险命令
  - allow_patterns 允许子串
- GET/POST /api/super_agent/command_policy；
- health 暴露 mode/patterns/allow_patterns；
- watchdog 使用可配置策略；
- 模式 allowlist 下：
  - 未匹配 allow_patterns 的 shell job → not_allowlisted → job/kill；
- 版本号 2.11.96 → 2.11.97，缓存标记 2.11.97-command-allowlist。

## 验证

实机 allowlist 测试：

- allow_patterns=[Start-Sleep]
- 后台 ping -n 60 127.0.0.1 → not_allowlisted → killed
- 后台 Start-Sleep -Seconds 60 → 保持 running
- 测试后恢复 blocklist

super_agent_runtime_check.py 全部 PASS
super_agent_ui_contract_check.py 全部 PASS
