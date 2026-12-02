# AGI 生态闭环 · 第 5 轮：统一 trace / 研究反哺 / 失败复盘

## 新增

- `try_local_task` 统一 trace 包装：
  - kind=local_task, text, backend, detail, ok, ms；
  - 覆盖生态体检、失败复盘、研究回答、交付等本地任务；
- 交付 LLM 上下文加入最近研究笔记；
- 新任务：`失败复盘` / `故障复盘`；
  - 读取 lessons.jsonl 失败样本；
  - 输出 failed_stages / rounds / gate 与后续建议；
  - 不自动回滚外部发布。

## 实机结果

```text
生态图：88/100 balanced
节点：14/16 ok，critical_ok=True，pending=0
anomalies=['app_flapping']

trace：
local_task 生态体检 ok=true 3944ms
local_task 生态体检 ok=true 3267ms
local_task 失败复盘 ok=true 3.7ms
```

## 测试

```text
test_failure_review_task PASS
test_research_answer_task PASS
test_ecosystem_* PASS
```

## 说明

测试文件历史截断已修复：
- 从 a839f7af 恢复 2 个生态测试；
- 研究回答测试定向补回；
- 新增独立 test_failure_review.py。