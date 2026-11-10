# App 2.4.93（2026-11-10，PATCH · Super 密钥接入）

## 主题

V2 主链 LLM 模式优先使用主项目 .env 的 Super-Agent_API_KEY。

## 改动

- _load_v2main_env 读取 .env
- 优先 Super-Agent_API_KEY，其次 DGTF_API_KEY
- 映射到 DEEPSEEK_API_KEY，不打印密钥
- LLM 实测：done / 14 字

## 验证

- llm_status configured=true PASS
- llm 模式 done PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 回退 2.4.92；不读取 .env。
