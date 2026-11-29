# Meta-DGTF App V2.16.154

## 改进（SA 自迭代）

- 侧边栏「本地 LLM」改为读取 `/api/health.hybrid_chain.llama` 主模型，
  优先显示 llama.cpp 8080 的 GGUF 模型。
- `/api/health` 的 body 约 300 字符截断时，用正则兜底解析模型 ID。
- 实机显示：`Qwen3.6-35B-A3B-GGUF`，状态灯 ok。
- selftest 新增检查：`_hybridLocalInfo` / `Qwen3.6-35B-A3B-GGUF` / 正则兜底。

## 自检
```text
App selftest：PASS 614 / FAIL 0（新增 1 项）
```