# App V2.11.291 发布说明

日期：2026-11-17
主题：满血版——多轮上下文 + 实时过程 + 联网

## 多轮上下文

- 新增 dgtf_super_agent/src/history.py；
- 有界 12 轮，损坏降级，空值不污染历史；
- App dispatch 前后读写 ctx["history"]；
- remote 使用 llm.chat(messages) 支持完整多轮；
- workbuddy_chat 把历史压成对话记录前置。

## 实时过程

- dispatch 支持 async：POST 立即返回，后台线程执行；
- emit 每步（≥0.7s 节流）刷新 run.timeline；
- RemoteExecutor emit 透传；
- timeline 补齐 start/phase/tool_call/tool_result/text/error/retry/delegate 映射。

## 联网

- 新增 web_search.py（Bing HTML，免费无 key）；
- RemoteExecutor 注入 search_fn；
- 对话实时词触发 RAG 预检索，答案标注来源；
- 外网不通时诚实地 SKIP/说明局限。

## 验证

- 多轮实测：先统计 src 下 py=75，再问其中 adapters 数量，准确答 12；
- 实时：浏览器运行中即显示过程；
- 联网：科技新闻给出央视/澎湃/Hacker News 等来源；
- 新增 scripts/test_sa_full_power.py 并接入 final_acceptance。

版本号 2.11.290 → 2.11.291。
