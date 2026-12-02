# AGI 生态闭环 · 第 19 轮：官方爬取 API 优先

## 爬取 provider 链

```text
DGTF_API_KEY / DEEPSEEK_API_KEY
  → DeepSeek /v1/tools/fetch 首选
TAVILY_API_KEY
  → Tavily Extract
否则
  → Jina Reader
  → HTML 正文提取
  → Selenium Edge 渲染回退
```

## 新增

- `_deepseek_fetch`：POST /v1/tools/fetch，返回 Markdown content；
- `_tavily_extract`；
- `_jina_reader`；
- 新任务：`网页抓取 <url>`；
- 研究回答自动使用爬取正文。

## 实机验证

```text
网页抓取：https://docs.python.org/3/library/asyncio.html
  ENGINE deepseek_fetch
  CHARS 2151
  TITLE asyncio — Asynchronous I/O
  证据 docs/reports/web_fetch_*.json
```

## 说明

- DeepSeek fetch 优先于 Tavily Extract；
- 密钥只从 .env/环境读取；
- 结果缓存/留痕。