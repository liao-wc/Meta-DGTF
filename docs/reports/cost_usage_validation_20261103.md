# 官方成本 usage 字段验证报告

时间：2026-11-03T13:42:00+08:00

## 目标

验证 V2.2.125 是否把官方计费所需字段写入 packed：

- prompt_tokens
- completion_tokens
- prompt_cache_hit_tokens
- prompt_cache_miss_tokens
- search_calls / fetch_calls / fetch_fails

## 验证跑

- run_id：20261103_133528_a10f1c
- 题目：成本字段验证：2+2等于几？
- 引擎：Meta-DGTF-V2.2.125.py
- 时间：13:35–13:42（周二，空闲时段）
- llm_tokens：765,062
- calls：98

packed.api_usage：

    prompt_tokens：724,722
    completion_tokens：40,340
    prompt_cache_hit_tokens：236,800
    prompt_cache_miss_tokens：487,922
    search_calls：3
    fetch_calls：2
    fetch_fails：2
    usage_has_cache_fields：true

## 官方计费

价格来源：https://api-docs.deepseek.com/zh-cn/quick_start/pricing/

deepseek-flash 空闲时段：

- 输入缓存命中：¥0.02/M
- 输入缓存未命中：¥1.00/M
- 输出：¥4.00/M
- Search：¥5/1000 次成功
- Fetch：¥5/1000 次成功

计算：

    cache hit：236800 / 1e6 × 0.02 = 0.004736
    cache miss：487922 / 1e6 × 1.00 = 0.487922
    output：40340 / 1e6 × 4.00 = 0.16136
    token 小计：0.654018

    search：3 / 1000 × 5 = 0.015
    fetch：fetch_calls=2，fetch_fails=2，成功=0 → 0

    官方总成本：¥0.669

## 工具

- scripts/official_cost.py
- docs/cost_official_rates_20261103.json

## 结论

V2.2.125 已能记录官方完整计费分项；official_cost.py 可从 packed 自动读取并精确计算。

旧产物没有 split 字段，只能给官方区间；V2.2.125 之后的新产物可精确到分。
