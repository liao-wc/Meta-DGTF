# App V2.11.107 发布说明

日期：2026-11-13
主题：Super Agent 统一 KEY 与 V2/团队真实执行闭环

## 统一 LLM 凭证

- 新增 dgtf_app/llm_credentials.py 单一凭证入口；
- KEY 优先级：
  Super_Agent_API_KEY → DGTF_API_KEY → DEEPSEEK_API_KEY → OPENAI_API_KEY；
- apply_env() 将解析结果镜像到旧环境变量：
  DGTF_API_KEY / DEEPSEEK_API_KEY / OPENAI_API_KEY / Super_Agent_API_KEY；
- App 启动、V2 链、DSH 子进程、引擎运行器、LLM 客户端统一使用；
- 新增 GET /api/super_agent/llm_credentials：
  只返回来源、指纹、脱敏值、别名状态，不返回密钥；
- /api/agent/v2main/llm_status 返回 Super_Agent_API_KEY；
- 剩余默认密钥变量名统一为 Super_Agent_API_KEY。

## V2 / 团队闭环

- V2 explicit 任务真实走 Super Agent remote key：
  llm_source=super_agent_remote；
- V2 注入工作区只读上下文；
- 团队任务入队后自动启动 dispatcher；
- 子会话全部超时时自动降级本地输出，标记 fallback=team_local，避免整单失败。

## 验收

新增：

- scripts/super_agent_llm_key_check.py
- scripts/super_agent_v2_check.py
- scripts/super_agent_team_check.py

全量验收扩展到 13 套：

passed = 13
total = 13
ok = true

其中：

- key_source=Super_Agent_API_KEY；
- 环境别名已设置；
- 响应不含真实密钥；
- V2 真实远程调用完成；
- 团队任务降级完成；
- 浏览器、本地、worktree、Source、Outbox、GitHub、飞书全部 PASS。

版本号 2.11.106 → 2.11.107，缓存标记 2.11.107-super-agent-key-closure。
