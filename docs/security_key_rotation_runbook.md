# API Key 轮换与 git 历史清理 Runbook

适用：2026-11-15 归档明文密钥事件（docs/security_incident_20261115_keys.md）。

## 1. 先轮换，再清理历史

必须先在服务商侧轮换，避免清理期间旧 Key 仍可用。

## 2. 轮换步骤

### DeepSeek / Super Agent Key

1. 在 DeepSeek 控制台吊销旧 Key；
2. 创建新 Key；
3. 仅写入本机 .env，不写入仓库、不贴到对话：
   - Super_Agent_API_KEY=<新Key>
4. 重启 App；
5. 验证统一 KEY：
   python scripts/llm_credentials_check.py

### GitHub

1. 吊销旧 PAT；
2. 新建最小权限 token；
3. 通过环境变量 GITHUB_TOKEN 注入，不写仓库；
4. 配置并验证：
   python scripts/configure_outbox_channel.py --channel github --token-env GITHUB_TOKEN --repo <owner/repo> --apply
   python scripts/super_agent_outbox_credentials_check.py
   python scripts/super_agent_outbox_preflight_check.py

### 飞书 Webhook

1. 在飞书群机器人中重置 Webhook；
2. 通过 FEISHU_WEBHOOK_URL 注入；
3. 配置并验证：
   python scripts/configure_outbox_channel.py --channel feishu --webhook-env FEISHU_WEBHOOK_URL --apply
   python scripts/super_agent_outbox_preflight_check.py

## 3. 验证无新泄露

python scripts/secret_scan.py
python scripts/file_integrity_check.py
python scripts/app_version_check.py

要求：

- tracked_secret_hits=0；
- file_integrity bad=0；
- app_version_check PASS。

## 4. git 历史清理（需人工授权）

前置：

1. 所有并发会话停止写入；
2. 备份仓库镜像；
3. 确认新 Key 已生效且旧 Key 已吊销；
4. 安装 filter-repo（当前未在 PATH）：
   python -m pip install --user git-filter-repo
   可执行文件：C:\Users\<user>\AppData\Roaming\Python\Python313\Scripts\git-filter-repo.exe
5. 运行前必须先修复仓库完整性：本机 git fsck 报
   commit 0220fc6b... 到缺失对象 4e744839... 的损坏链接；
   filter-repo 会因 fast-export 无法解析缺失对象而失败。
   需先从远端/备份恢复缺失对象，或经授权移除损坏 refs，
   直到 git fsck 无 broken link 后再执行。
6. 必须关闭提交签名，否则 1Password 签名会阻断 filter-repo：
   git config commit.gpgsign false
   （或在命令环境设置 GIT_CONFIG_KEY_0=commit.gpgsign / VALUE_0=false）

建议：

git filter-repo --replace-text replacements.txt --force

可以直接使用仓库内已提交的正则规则文件，避免落盘真实密钥：

scripts/security_history_replacements.txt

命令示例（先去掉 # 注释，避免 filter-repo 把注释当 literal）：

Get-Content scripts/security_history_replacements.txt |
  Where-Object { $_ -notmatch '^\s*#' -and $_.Trim() } |
  Set-Content dgtf_memory/security_replacements_tmp.txt

git filter-repo --replace-text dgtf_memory/security_replacements_tmp.txt --force

若 main 历史缺失对象 4e744839，先按 docs/git_repo_integrity_20261115.md
在镜像副本中做 graft + filter-repo 验证，主仓库操作需用户授权。

说明：filter-repo 已安装但不在 PATH：
C:\Users\<user>\AppData\Roaming\Python\Python313\Scripts\git-filter-repo.exe

完成后：

1. 协调所有会话重新 clone；
2. 运行 full34 与 acceptance_cycle；
3. 复核 secret_scan。

禁止：

- agent 自行 force push；
- reset --hard；
- 删除项目数据。

## 5. 监控

- 复核 DeepSeek/GitHub/飞书使用记录；
- 观察异常调用与费用；
- 保留本次事件报告与提案 prop-manual-85f057be49。
