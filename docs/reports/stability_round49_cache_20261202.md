# 第49轮：直连问答短 TTL 缓存，重复问题 0.45s

## 前沿检索（本轮依据）

- agentic patterns：fallback chain / retry / cached response；
  https://github.com/camilooscargbaptista/agentic-ai-patterns
- LLM self-verification 局限：外部验证优于纯自评；
  https://proceedings.iclr.cc/paper_files/paper/2025/hash/f3c5e56274140e0420baa3916c529210-Abstract-Conference.html
- MCP tools 模型可控调用；
  https://modelcontextprotocol.io/specification/2026-07-28/server/tools.md

## 本轮改进

- 直连纯对话成功答案缓存：
  - 同问题规范化后10分钟复用；
  - 工具任务不缓存；
  - backend=cache，workers=cache；
  - 上限120条，LRU淘汰。

## 真实 E2E

  FIRST  4.94s sa_direct/remote
  SECOND 0.45s sa_direct/cache

## 回归

- 对话评测：28/28 PASS。
- 对话/编排测试：56 passed。
- fast_gate：42/42 PASS。
- App 2.16.358，health warnings=[]。
- guard project_ok=True，仅 app_cpu_high/app_flapping（低风险）。
- 余额 ¥12.85。