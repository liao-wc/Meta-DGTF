# App V2.16.132（2026-11-28）

## health 误报修复
- legacy 8772/8773 退役后，local_autonomy 仍按 legacy 链路判 False，health 长期挂 warning。
- 改为 hybrid 三车道 + 模式文件判定：llama/forge/ollama 就绪时 local_chain/local_llm=True。
- by_design=True 时不再进入 health warning；真实 local_chain 读数仍保留。