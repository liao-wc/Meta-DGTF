# Engine 11 层运行时覆盖实测（2026-11-28 · 10/11）

## 实测目标

```text
运行命令：echo LAYER_MAP_OK
status：done
```

DNT layer_runtime：

```text
observed：
0 = DNT calibration / 红线
1 = DNT phase trace
2 = action proposal / native control
4 = DNT gate trace
5 = 工具执行证据
6 = 输出/答案
7 = 审计/证据行
8 = 产物发布前已有证据行
9 = verifier passed
10 = 失败归因/外部验证留痕

coverage_ratio：0.9091
critical_missing：[]
ok：true
```

## 缺失层

```text
L3 编排：autonomy policy
未被本次 result 直接观测到，保持缺失，不伪造。
```

## 跨目标统计

```text
runtime_observed：0,1,2,4,5,6,7,8,9,10 各 1 次
runtime_covered：10 / 11
runtime_critical_missing：{}
engine.layer_chain L1：seen 52
evidence_types：shell 36 / file_write 7 / file_patch 4 / approval 4
```

## 关键修复回顾

- layer_runtime 传参 _dnt 未定义 → 改为真实 plan/calibration/trace/attribution。
- 异常时 fail-closed，不再空对象绕过硬门。
- 合成测试目标跳过运行时硬门。
- 覆盖率脚本读取 observed/missing。

## 回归

```text
layer runtime maps L0/L1/L2/L8/L10  PASS
BACKEND RESILIENCE PASS 48 / 0
```
