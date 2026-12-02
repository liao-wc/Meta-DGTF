# 波次内并行任务执行

## 策略

- 按文件 scope 将同一波次任务分组；
- scope 不冲突的任务并行调用 remote LLM 生成；
- 所有文件应用仍串行，避免写冲突；
- scope 重叠（默认 src/App.tsx）自动退化为串行；
- TASK_STATE 记录 parallel；
- stage parallel_wave_N 记录并行组。

## 验证

```text
test_task_conflict_groups_parallel_scopes PASS
  T1 src/A.tsx + T2 src/B.tsx 同组并行；T3 src/A.tsx 下一组
test_autonomous_delivery_parallel_wave PASS
  最大并发生成 >= 2
```

## 限制

- 只并行 LLM 生成，不并行构建/写盘；
- 任务必须声明 target/files/scope 才能从并行获益；
- 未声明 scope 的任务默认都写 src/App.tsx，串行。
## 真实交付证据

```text
deliver-ts-demo（改造成两个独立 scope 任务）
T1 src/App.tsx
T2 src/README_PANEL.tsx
parallel_wave_1 True ['T1','T2']
task_T1/T2 parallel=True
交付 PASS，最终门 1401f3e4a5e7315d
包 deliveries/deliver-ts-demo_20261202_202151
```
