# Planner 补证提示增益（2026-11-28）

## 样本任务

`将 tmp/planner_ab_gain.txt 里的 A 替换为 B，并确认替换后内容。`

## 结果（各 3 轮）

```text
with hints：tool=file_read，content=A（3/3）
without hints：tool=file_read，content=A（3/3）
write_tools：0 / 0
content_b：0 / 0
```

## 发现

- 本地 planner 稳定先选 file_read 取证，提示没有改变首个动作。
- 曾经单次出现提示后选择 shell 并成功写入，但不可复现。
- 单次观测不足以证明增益；多轮统计为 0。

## 后续方向

```text
允许一个目标内多步执行：先读 → 再写 → 再验证
而不是只规划一个动作
```