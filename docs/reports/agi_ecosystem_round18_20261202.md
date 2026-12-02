# AGI 生态闭环 · 第 18 轮：官方搜索 API 优先（DeepSeek Search）

## Provider 链

```text
DGTF_API_KEY / DEEPSEEK_API_KEY
  → DeepSeek Search API
TAVILY_API_KEY
  → Tavily Search API
BRAVE_API_KEY
  → Brave Search API
SERPER_API_KEY
  → Serper (Google)
GOOGLE_API_KEY + GOOGLE_CSE_ID
  → Google CSE
否则
  → Bing HTML 回退
```

## DeepSeek 接口

```text
POST https://api.deepseek.com/v1/tools/search
{ query, count, need_content:false }
Authorization: Bearer DGTF_API_KEY
```

## 实机验证

```text
web_search('python asyncio best practices')
  ENGINE deepseek_search
  → docs.python.org 官方文档优先
```

## 说明

- 密钥只从 .env/环境读取，不写入代码/日志；
- 结果缓存 v2；
- 失败自动降级到下一 provider。