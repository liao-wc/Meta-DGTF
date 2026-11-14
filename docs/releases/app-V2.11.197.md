# App V2.11.197 发布说明

日期：2026-11-14
主题：CADF 30 题扩展 A/B 通过

## 实验

10 个事实 × 3 种问法 = 30 题。

- provider：远端；
- model：deepseek-chat；
- key：Super_Agent_API_KEY；
- temperature：0；
- baseline：完整合成上下文；
- pruned：仅相关证据片段。

## 结果

正确率：

baseline = 30/30
pruned   = 30/30

Token：

baseline = 31773
pruned   = 1847
降幅     = 94.2%

评分方式：自动精确匹配，不是人工盲评。

结论：

cadf_equivalent_correct_30（pilot 通过）

## 建议

不要直接全量接入。先以配置开关灰度：

- 保留 baseline 对照；
- 监控正确率、token、延迟；
- 任一指标回退立即回滚。

产物：

docs/context_ab_latest.json

版本号 2.11.196 → 2.11.197，缓存标记 2.11.197-cadf-30。
