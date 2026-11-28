# App V2.16.133（2026-11-28）

## hybrid 本地判定端点修复
- hybrid preset 覆盖主推理 api.base_url，但本地双判/自省端点仍指 8773。
- 8773 已退役，导致本地任务反复失败回退大模型，1+1 也跑数分钟。
- preset_overrides 增加 output.local_llm.url → Forge 8081 / qwen3-4B。