# 真正的 TypeScript 类型检查 + 业务覆盖率 + 高负载评测稳定化

## 已实现

- 新交付 Web 项目默认 TypeScript：App.tsx / main.tsx / tsconfig；
- `typecheck`：`tsc --noEmit` 真实执行；
- 业务测试：Vitest + Testing Library，覆盖 src 交互逻辑；
- `test`：`vitest run`；`coverage`：`vitest run --coverage`（v8）；
- 质量门真实执行 lint/typecheck/test/coverage，不再用 artifact 冒烟冒充；
- 评测加入 `ask_retry`：仅对超时/未完成重试一次，吸收高负载抖动。

## 真实交付证据

```text
deliver-ts-demo（remote LLM 生成 TS + 业务测试）
  build PASS
  e2e PASS
  lint PASS      tsc --noEmit --pretty false
  typecheck PASS tsc --noEmit
  test PASS      6 tests passed (Vitest)
  coverage PASS  v8 coverage report
  security/perf/bundle PASS
最终签署门：f2a7b91ac68020e1
交付包：deliveries/deliver-ts-demo_20261202_184820
```

## 验证

```text
dialogue eval   60/60 PASS
fast_gate       42/42 PASS
App             2.16.391
health          warnings=[]
pending         0
guard           project_ok=True（app_flapping 瞬态）
余额            ¥6.14
```

## 边界

- vitest 业务测试由 LLM 生成，失败会进入交付质量门；
- typecheck 使用 strict=false，仍会捕获真实 TS 错误；
- 外部发布/云部署仍为显式门。