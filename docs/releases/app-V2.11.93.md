# App V2.11.93 发布说明

日期：2026-11-13
主题：GitHub 专用出站通道

## 改动

- Source webhook 解析 GitHub 上下文：
  - repository.full_name
  - issue.number / pull_request.number
  - comment.id
  - actor
- source_context 写入统一 run 与 Outbox result；
- Outbox 新增 github 通道：
  - repo
  - api_base
  - token / token_env
- 调用 GitHub API：
  POST /repos/{repo}/issues/{number}/comments
- Authorization: Bearer token；
- channels GET 对 token 脱敏；
- 新增 scripts/super_agent_github_outbound_check.py：
  - 本地 mock GitHub API；
  - 签名 source webhook；
  - 验证 GitHub comment 实际送达；
- 修复统一任务内部调用不启动 Outbox dispatcher 的问题；
- 版本号 2.11.92 → 2.11.93，缓存标记 2.11.93-github-outbound。

## 验证

super_agent_github_outbound_check.py 全部 PASS：

- channels.saved
- channels.token_hidden
- source.ticket: kind=answer
- source.context: repo=test/repo, issue_number=42
- github.received
- github.auth: Bearer dummy-token
- github.body
- outbox.sent:
  delivery_result 包含 github 201、repo、issue

super_agent_runtime_check.py 继续全部 PASS
