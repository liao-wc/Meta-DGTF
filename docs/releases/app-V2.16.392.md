# Meta-DGTF App V2.16.392

## 质量闭环与资源隔离

- tsconfig strict=true；
- Vitest v8 覆盖率阈值 50/40/50/50；
- typecheck/test/coverage 失败自动回 LLM 修复并重跑（最多2轮）；
- 本地模型资源隔离脚本 + eval 自动隔离/恢复。
