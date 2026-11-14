# App V2.11.196 发布说明

日期：2026-11-14
主题：CADF 上下文裁剪 A/B（Super Agent KEY 远端）小样本通过

## 实验

provider = remote
model = deepseek-flash
key 来源 = Super_Agent_API_KEY（统一 KEY）
temperature = 0
3 个带编号事实，baseline 全文 vs pruned 仅相关片段。

## 结果

正确率：

baseline = 3/3
pruned   = 3/3

token：

baseline = 3932
pruned   = 196
降幅     = 95.0%

wall：

baseline 约 0.5–0.9s/题
pruned   约 0.6–0.7s/题

结论：

cadf_equivalent_correct

## 限制

仅 3 题，样本太小，不能据此直接生产接入；建议扩大到至少 30 题并加入答案相关性盲评后再灰度。

产物：

docs/context_ab_latest.json

版本号 2.11.195 → 2.11.196，缓存标记 2.11.196-cadf-remote。
