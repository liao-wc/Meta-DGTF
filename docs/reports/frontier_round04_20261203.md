# 前沿路线 · 第 4 轮：批量结构化重构 3/3

## 前沿检索

- SWE-Refactor / RefactorBench：move method、extract/move 是标准重构类型；
- RepoAI：多智能体 + 检索增强用于重构；
- 结论：先做单 agent + 结构化工具 + 目标测试，再扩展多智能体。

## 批量评测

```text
case 1: move_function mul (a.py → b.py)   before=false after=true steps=2
case 2: replace_in_file a-b → a+b           before=false after=true steps=2
case 3: append_feature mul                   before=false after=true steps=2
结果：3/3 = 100%
```

诚实说明：n=3，95% CI 43.8%–100%，只能证明“可用”，不能证明稳定。

## Benchmark 汇总

新增 internal_refactor_batch 行；与官方 n=370、内部 54 任务并列。

## 环境

```text
APP 2.16.451
warnings=[]
pending=0
余额 ¥8.44
```