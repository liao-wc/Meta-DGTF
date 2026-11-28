# Engine 11 层运行时覆盖实测（2026-11-28 · 11/11）

## 实测目标

```text
运行命令：echo L3_COVERAGE_OK
status：done
```

## 运行时覆盖

```text
observed：
0 = DNT calibration / 红线
1 = DNT phase trace
2 = action proposal / native control
3 = autonomy.policy
4 = DNT gate trace
5 = 工具执行证据
6 = 输出/答案
7 = 审计/证据行
8 = 产物发布前已有证据行
9 = verifier passed
10 = 失败归因/外部验证留痕

coverage_ratio：1.0
critical_missing：[]
ok：true
```

## L3 证据来源

```text
autonomy_policy：schema/ task_chars/ capability_class/ retry_strategy/ memory_lessons
```

说明 policy 真实构建了本轮任务，result.meta 记录该事实后再进入 DNT 运行时覆盖。

## 跨目标统计

```text
runtime_observed：0-10 全部 1 次
runtime_covered：11 / 11
runtime_critical_missing：{}
```

## 关键修复

- layer_runtime 传参从未定义 `_dnt` 修正为真实 plan/calibration/trace/attribution。
- 异常 fail-closed，不再空对象绕过硬门。
- L0/L1/L2/L8/L10 映射到真实字段。
- L3 由 autonomy.loop 记录 policy 元数据。

## 回归

```text
layer runtime maps L3 policy  PASS
BACKEND RESILIENCE PASS 49 / 0
```
