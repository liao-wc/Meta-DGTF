# 前沿路线 · 第 11 轮：SimpleQA 全量 runner

## 前沿检索

- AMA-Bench：长程 agent memory 需要状态/动作/观察轨迹；
- harness 实践：checkpoint + budget window + 失败恢复；
- 结论：全量 benchmark 必须可续跑、可预算门控。

## 新能力

```text
scripts/simpleqa_full_runner.py
- 批次执行（默认 total=4332）
- 断点续跑 dgtf_memory/evals/simpleqa_full_progress.json
- 余额预算门（默认 ¥2.0 停止）
- 官方 grader 汇总 + Wilson CI
```

## 验证（非全量）

```text
batch=1 offset=0 → next=1
再跑 batch=1 → offset=1 → next=2
进度文件保留 rows/batches/balance
```

说明：只验证 runner 的批处理/续跑/预算门，没有跑完整 4332 题。

## 环境

```text
APP 2.16.455
warnings=[]
pending=0
余额 ¥7.35
```