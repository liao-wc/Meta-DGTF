# 外部盲评包 v1（语义 rubric）

> 目的：把“过程保真”延伸为可独立评审的语义质量证据；本包**尚未收到外部评分**。

## 文件

- `review_sheet.jsonl`：8 条匿名样本（问题/答案/过程签名）；
- `rubric.md`：1–5 分 rubric（relevance/evidence/ambiguity/tension/risk/overall）；
- `scores_template.csv`：评审者填写模板；
- `_private_mapping.json`：解盲映射（评审者不应看到）。

## 组成

- 4 条预注册盲测（local 链，过程保真 4/4）；
- 4 条已验证生产答案（verified production）；
- 全部去除引擎/App/模型身份，只保留问题、答案、过程签名。

## 使用

1. 把 `review_sheet.jsonl` + `rubric.md` + `scores_template.csv` 交给独立评审者；
2. 评审者只填 `scores_template.csv`，不改行；
3. 回收为 `scores.csv` 后运行：`python scripts/score_blind_review.py`；
4. 汇总结果写 `scores_summary.json`，并回填 Claims Ledger C12。

## 当前状态

- 包已导出：8 条；
- 评分：**pending**（无 scores.csv）；
- 因此 C12 仍为 partial：没有外部语义评分，就不宣称语义验证完成。
