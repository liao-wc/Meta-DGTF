# App V2.11.85 发布说明

日期：2026-11-13
主题：外部 Source webhook 接入

## 改动

- 新增 sources.json 配置：
  - name
  - type
  - enabled
  - secret
  - allowed_actors
- 新增接口：
  - GET /api/super_agent/sources
  - POST /api/super_agent/sources/webhook?source=NAME
- 支持鉴权：
  - X-SuperAgent-Secret 明文 Secret
  - X-Hub-Signature-256 HMAC SHA256
- 支持载荷解析：
  - task
  - GitHub comment.body / issue.title / issue.body
  - message.text
- actor 可白名单限制；
- webhook Source 进入统一 Ticket/Mandate/Outbox；
- 新增验收脚本 scripts/super_agent_source_check.py；
- 版本号 2.11.84 → 2.11.85，缓存标记 2.11.85-source-webhook。

## 验证

super_agent_source_check.py：全部 PASS

- sources.listed
- source.ticket: kind=answer, status=done
- source.mandate: source=webhook, actor=tester
- source.bad_secret: 401
- source.actor_denied: 403

super_agent_runtime_check.py：全部 PASS
