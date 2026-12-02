# 自主交付 v2.2：真实质量门（lint/test/coverage）

## 新增

- 新交付脚手架内置 `tests/artifact.test.cjs`；
- lint：`node --check`；
- test：`node --test`；
- coverage：`node --test --experimental-test-coverage`；
- 交付质量门实际执行并写入 manifest/DELIVERY 证据；
- 原有 build/e2e/perf/bundle/security 保留。

## 全新产品真实交付

```text
产品：deliver-quality-demo
自主立项 remote LLM
确认基线
自主交付 32.7s PASS
  task_T1/T2/T3
  build_1 / e2e / quality
  lint      PASS  node --check
  test      PASS  1 passed
  coverage  PASS  100% (artifact smoke)
  performance PASS load 531ms
  bundle    PASS  145,797 bytes
  security  PASS
交付包：deliveries/deliver-quality-demo_20261202_182810
最终签署门：4ac57716c1afb4d6
```

## 验证

- App 2.16.390，health=[]；
- fast_gate rc=0；
- 交付单测通过；
- 逐任务生成/E2E 自动修复/失败回滚保持。

## 边界

- typecheck 未配置（JS 项目）；
- coverage 是 artifact 冒烟测试覆盖，不是完整业务代码覆盖；
- 外部发布/云生产部署仍为显式门；
- 高负载下整体 dialogue eval 仍可能偶尔抖动。