# 质量闭环 + 本地模型资源隔离（最终）

## 1. 自动修复 typecheck/test/coverage

- 质量门失败时把 typecheck/test/coverage 错误回 LLM；
- 修复代码/测试 → 重建 → 重跑 E2E+质量门；
- 最多2轮，仍失败则回滚；
- 单测覆盖修复循环。

## 2. strict + 覆盖率阈值

- tsconfig `strict: true`；
- Vitest v8 coverage 阈值 statements/lines/functions 50、branches 40；
- 质量门真实执行 `tsc --noEmit`、`vitest run`、`vitest run --coverage`。

真实交付 `deliver-strict-demo`：

```text
lint/typecheck PASS tsc --noEmit
test PASS 1 test
coverage PASS v8 thresholds
build/e2e/perf/security PASS
最终签署门：74f4930bb9c8668d
交付包：deliveries/deliver-strict-demo_20261202_190821
```

## 3. 本地模型资源隔离

- 新增 `scripts/local_model_resource_guard.py`；
- 12 逻辑 CPU 分配：35B→0-3、4B/ollama→4-5、0.5B→6-7、BGE→8、App/eval→9-11；
- 35B/4B 降优先级；
- eval 自动 isolate，结束自动 restore；
- 已验证恢复后 App affinity 恢复全核。

## 验证

```text
isolated dialogue eval 60/60 PASS
fast_gate 42/42 PASS
App 2.16.392
health=[]
pending=0
guard project_ok=True（app_flapping 瞬态）
余额 ¥5.52
```

## 边界

- 资源隔离依靠 CPU 亲和/优先级，不是硬实时；
- strict 下单测由 LLM 生成，失败会自动修复；
- 外部发布/云部署仍显式门。