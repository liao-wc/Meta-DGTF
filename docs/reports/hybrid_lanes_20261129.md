# Hybrid 本地三车道实测（Round 41，2026-11-29）

## 三条车道
```text
llama 8080：HTTP 200，模型 qwen3.6-35b-a3b（35B）
forge 8081：HTTP 200，模型 qwen3:4b-instruct-cpu 等
ollama 11434：HTTP 200，qwen3:4b-instruct-cpu 等
```

## 发现的不一致
```text
dgtf_memory/hybrid_chain_mode.json：mode=hybrid
但 hybrid_ecosystem.status() 独立进程读数为 mode=legacy，
hybrid_ready=false、sa_ready=false。

根因：hybrid_chain.health_snapshot 默认读环境变量 DGTF_LOCAL_CHAIN，
未设置时回退 legacy，没有读 mode 文件；
App /api/health 有单独的 mode 文件兜底，所以 health 显示正常。
```

## 结论
```text
本地三车道服务和模型都真实可用；
状态面板与 mode 文件的一致性仍需修复，
否则外部脚本读 hybrid 状态会误判。

修复需要改 dgtf_app/hybrid_ecosystem.py，
按发布门禁需升 App 版本；本轮先记录，不冒进改。
```