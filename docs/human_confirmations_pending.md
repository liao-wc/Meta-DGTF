# Meta-DGTF 待人工确认清单（2026-11-14）

当前目标 active / armed，自动门禁已全绿：

- FAST GATE：32/32 PASS
- silent14：14/14 PASS
- full34：34/34 PASS
- 最新 App：2.11.249

以下事项自动侧**无法替用户确认**，需人工选择。未确认前系统保持保守默认。

## 1. CADF 人工盲评（已取消）

2026-11-16 用户决定：去掉 CADF 人工盲评要求，不再作为灰度前置条件。

- 自动 A/B 与独立判官证据保留；
- 人工票数不再计入生产就绪门禁；
- CADF 自动裁剪保持现状，是否灰度由后续单独立项决定。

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

## 4. 生产计费口径（已确认）

状态：confirmed。采用 DeepSeek 官方 USD 价目 + PBOC/CFETS 结算日中间价快照；
记录 fx_date/fx_source，历史成本不因后续汇率变化重算。

详见：docs/billing_fx_policy.md

## 5. 工作区并发未提交修改

状态：git status 约 520 条并发代理修改，自动侧未擅自清理。

需要用户确认：

1. 是否允许按范围清理/归档；
2. 哪些并发会话的改动需要保留；
3. 是否指定单一提交负责人。

## 6. 已暴露旧 API Key 轮换与 git 历史清理

状态：2026-11-16 已完成 graft+filter-repo 历史重写，并 force push main/tags/branches；fsck=0，历史密钥模式命中0。详见 docs/security_history_cleanup_20261116.md。

需要用户：

1. 轮换 DeepSeek / GitHub / 飞书所有暴露过的 Key；
2. 已完成历史重写与 force push；并发会话需重新 clone；
3. 旧 Key 轮换仍需人工执行；GitHub 服务端旧对象 GC 时间由平台决定。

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
