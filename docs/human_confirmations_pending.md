# Meta-DGTF 待人工确认清单（2026-11-14）

当前目标 active / armed，自动门禁已全绿：

- FAST GATE：32/32 PASS
- silent14：14/14 PASS
- full34：34/34 PASS
- 最新 App：2.11.228

以下事项自动侧**无法替用户确认**，需人工选择。未确认前系统保持保守默认。

## 1. CADF 人工盲评

状态：自动化与独立判官均为 not worse，但人工票数 = 0，CADF 保持 disabled。

需要用户：

1. 打开 App：https://127.0.0.1:8765
2. 进入 Super Agent 面板 → CADF 盲评；
3. 完成至少 10 张盲评票；
4. 告知是否开启灰度。

证据：

- docs/context_ab_independent_judge.json
- docs/proposals_self_review_latest.json

## 2. 真实 GitHub / 飞书凭据

状态：github_configured=false、feishu_configured=false，仅有 file 通道。

需要用户：

1. 在运行环境设置密钥（不要写入仓库）：
   - GITHUB_TOKEN
   - FEISHU_WEBHOOK_URL
2. 配置通道（默认 dry-run，--apply 才写入）：

```
python scripts/configure_outbox_channel.py --channel github \
  --token-env GITHUB_TOKEN --repo <owner/repo> --apply
python scripts/configure_outbox_channel.py --channel feishu \
  --webhook-env FEISHU_WEBHOOK_URL --apply
```

3. 验证：

```
python scripts/super_agent_outbox_credentials_check.py
python scripts/super_agent_outbox_preflight_check.py
```

## 3. _audit_tmp 归档清理策略

状态：归档已有，自动清理保持关闭。

需要用户确认保留天数（建议 30 天）并授权执行：

```
python scripts/cleanup_audit_tmp.py --days 30          # 预演
python scripts/cleanup_audit_tmp.py --days 30 --apply  # 授权后
```

## 4. 生产计费口径

状态：已按 DeepSeek 官方价目与 PBOC/CFETS 2026-11-13 中间价 6.7152 计算快照成本。

最新环境真跑：

- llm_calls = 20
- llm_tokens = 83466
- cost_usd = 0.023153
- cost_cny = 0.1555

需要用户确认：

1. 生产计费是否采用 PBOC 中间价快照；
2. 结算时点与汇率刷新频率；
3. 是否接受当前 USD/CNY 双口径展示。

## 5. 工作区并发未提交修改

状态：git status 约 520 条并发代理修改，自动侧未擅自清理。

需要用户确认：

1. 是否允许按范围清理/归档；
2. 哪些并发会话的改动需要保留；
3. 是否指定单一提交负责人。

## 6. 已暴露旧 API Key 轮换与 git 历史清理

状态：35 个归档文件工作树已脱敏，但 git 历史仍保留旧值。

需要用户：

1. 轮换 DeepSeek / GitHub / 飞书所有暴露过的 Key；
2. 授权后使用 git filter-repo 重写历史，并协调并发会话重新 clone；
3. 禁止 agent 自行 force push / reset --hard。

历史精确范围：2 个提交、35 个路径（宽泛 sk- 56 提交/354 路径含代码示例）。

**额外阻断**：main 历史 commit 0220fc6b 的 parent 4e744839 缺失，
origin 也未发送该对象；需先从其他完整 clone/备份恢复，或授权 graft 截断。
详见 docs/git_repo_integrity_20261115.md 与提案 prop-manual-6b6d5054a8。

提案：prop-manual-85f057be49（high）。

事件记录：

docs/security_incident_20261115_keys.md

## 默认保持

在人工确认前：

- CADF 保持 disabled；
- 审计自动清理保持关闭；
- GitHub/Feishu 保持未配置，outbox 仅 file 通道；
- 不执行 git push / reset --hard / 删除项目数据。
