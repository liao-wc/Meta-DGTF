# Meta-DGTF App V2.16.147

## 修复

- `hybrid_ecosystem.status()` 在未显式设置 `DGTF_LOCAL_CHAIN` 时，
  以 `dgtf_memory/hybrid_chain_mode.json` 控制面为准，
  不再默认回退 legacy，导致状态面板与部署实际 mode=hybrid 不一致。

## 实机

```text
mode：hybrid
hybrid_ready：true
blocking：[]
llama 8080：ok，qwen3.6-35b-a3b
forge 8081：ok，qwen3:4b-instruct-cpu 等
ollama 11434：ok，qwen3:4b-instruct-cpu 等
```

## 兼容

- 环境变量显式设置时仍优先环境变量。