# App 2.4.26（2026-11-10，PATCH · 统计洞察）

## 主题

统计面板增加 done 率、平均 tokens、平均调用、Top 缓存工具。

## 改动

- /api/agent/stats 新增 done_rate/avg_tokens/avg_calls/top_cache_tool。
- App 统计字符串显示 done率、平均 tokens。
- 保留成本/趋势/CSV。

## 验证

- stats 字段 PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除洞察字段；缓存串回退 2.4.25。
