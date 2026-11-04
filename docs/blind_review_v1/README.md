# 外部盲评包 v1（语义 rubric）

> 目的：把“过程保真”延伸为可独立评审的语义质量证据；本包**尚未收到外部评分**。

## 文件

- `review_sheet.jsonl`：8 条匿名样本（问题/答案/过程签名）；
- `rubric.md`：1–5 分 rubric（relevance/evidence/ambiguity/tension/risk/overall）；
- `scores_template.csv`：评审者填写模板；
- `_private_mapping.json`：解盲映射（评审者不应看到）。

## 组成

- review_sheet.jsonl 含 readiness（answer_ready/quality/reason/flags），评审者据此判断截断/未完成；

- 4 条预注册盲测（local 链，过程保真 4/4）；
- 4 条已验证生产答案（verified production）；
- 全部去除引擎/App/模型身份，只保留问题、答案、过程签名。

## 使用

1. 把 `review_sheet.jsonl` + `rubric.md` + `scores_template.csv` 交给独立评审者；
2. 评审者只填 `scores_template.csv`，不改行；
3. 回收为 `scores.csv` 后运行：`python scripts/score_blind_review.py`；
4. 汇总结果写 `scores_summary.json`，并回填 Claims Ledger C12。

## 独立 AI 盲评（2026-11-04）

- 由独立盲评员（fresh context，仅读 review_sheet/rubric/template）评分；
- 8 条样本：overall **2.50**；
  - 4 条空/截断答案：**1.00**；
  - 4 条 verified production：**3.83**（6 维均分）；
- 主要问题：空答案仅剩过程元数据、证据/引用弱（2.0）、残余风险最弱（2.13）；
- 结论：与云端 proxy（2.52）方向一致，进一步确认“过程保真 ≠ 语义质量”；
- 但这是**AI 独立评审，不是人类外部盲评**；C12 仍 partial；
- 证据：scores_ai_independent.csv、scores_summary_ai.json、scores_summary_ai_groups.json。

## 云端独立评审（proxy，2026-11-04）

- 用 deepseek-chat 对 8 条匿名样本按 rubric 打分（**非人类外部盲评**，同属 DeepSeek 家族，存在同源偏差）；
- 总体 mean **2.52**；
  - 4 条 blind_v1（local 链）：mean **1.33**；
  - 4 条 verified production：mean **3.71**；
- 结论：**过程保真 ≠ 语义质量**；本轮 local 盲测过程 4/4 保真，但语义代理分很低；
- C12 仍为 **partial**：没有人类/真正独立外部评审，就不能宣称语义验证完成；
- 证据：scores_cloud_judge.csv、scores_summary_cloud_groups.json、cloud_judge_meta.json。

- 同一盲题 BL-03 的 local vs cloud 对照（proxy，匿名）：
  - local 答案 161 字，overall **1**；
  - cloud 默认链 283 字，overall **3**，但 ready=false；
  - 说明默认 cloud 语义优于 local 盲测，但仍未达到可直接交付；
  - 证据：docs/blind_cloud_contrast_20261104.json。

## 当前状态

- 包已导出：8 条；
- 评分：**pending**（无 scores.csv）；
- 因此 C12 仍为 partial：没有外部语义评分，就不宣称语义验证完成。
