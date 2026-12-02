# Benchmark 汇总（Wilson 95% CI）

| benchmark | n | pass | pct | 95% CI | file |
|---|---|---|---|---|---|
| internal_loop | 38 | 37 | 97.4% | 86.5-99.5% | agent_eval_loop_20261203_012515.json |
| simpleqa_old_prompt_n400 | 400 | 233 | 58.2% | 53.4-63.0% | agent_simpleqa_400_raw_20261203_011739.json |
| simpleqa_official_prompt_n20 | 20 | 3 | 15.0% | 5.2-36.0% | agent_simpleqa_20261203_032036.json |
| simpleqa_official_prompt_n50 | 50 | 15 | 30.0% | 19.1-43.8% | agent_simpleqa_20261203_034132.json |
| simpleqa_official_prompt_n100 | 100 | 62 | 62.0% | 52.2-70.9% | agent_simpleqa_20261203_034928.json |
| simpleqa_official_prompt_combined | 170 | 80 | 47.1% | 39.7-54.5% | n=3 |

说明：CI 基于二项 Wilson 区间；不同子集不可直接合并。
