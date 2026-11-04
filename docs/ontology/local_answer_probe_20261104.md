# 本地答案能力探测（2026-11-04）

直接自然语言请求本地 8773：
- prompt：请直接回答“创造与秩序的关系”；
- 返回：`{"suspicious_candidates":[],"ing_rephrased":false,"unsaid_is_escape":false}`；
- 这是任务 JSON/LoRA 输出，不是答案；

其他探测：
- 8772 `/v1/models` → 404；
- 8773 `/v1/models` → 仅 model=local。

## 诊断
- 本地 8773 是任务 JSON shim/LoRA，不是通用聊天模型；
- 仓库 .env 有云 key，但本次本地真跑配置指向 8773/local-shim，未使用云；
- 无法用于自由答案合成；
- 三 policy 真实答案为空，主因是本地模型能力/协议边界；
- 需要云模型作为主生成，或换通用本地模型。

证据：docs/local_answer_probe_latest.json。
