# Engine 11 层运行时覆盖实测（2026-11-28）

## 本轮发现的两个真实 bug

### 1. layer_runtime 被静默吞掉

dnt_gate 中：

```python
_runtime = layer_runtime(result, verified, _dnt)   # _dnt 未定义
except Exception:
    _runtime = {}                                  # 静默通过
```

后果：

```text
layer_runtime 永远是 {}
critical_missing 永远为空
运行时关键层硬门实际失效
```

修复：

```text
传参改为 plan
异常时 fail-closed：critical_missing=[runtime]
合成测试目标跳过运行时硬门
```

### 2. 覆盖率统计读错字段

原脚本读 layer_runtime.layers，实际字段是 observed/missing。已修正。

## 实测目标

```text
运行命令：echo LAYER_COVERAGE2
status：done
```

DNT layer_runtime：

```text
observed：
4 = DNT gate trace
5 = 工具执行证据
6 = 输出/答案
7 = 审计/证据行
9 = verifier passed

critical_missing：[]
coverage_ratio：0.4545
ok：true
```

## 跨目标统计

```text
runtime_observed：4,5,6,7,9 各 1 次
runtime_critical_missing：{}
runtime_covered：5 / 11
engine.layer_chain L1：seen 52
evidence_types：shell 35 / file_write 7 / file_patch 4 / approval 4
```

## 结论

```text
关键层 L4/L5/L7/L9 全覆盖
运行时硬门真实生效
11 层中 5 层有机器可核验证据
其余层（L0/L1/L2/L3/L8/L10）保持“未观测到不伪造”
```

## 回归

```text
dnt layer runtime fail-closed  PASS
BACKEND RESILIENCE PASS 47 / 0
```
