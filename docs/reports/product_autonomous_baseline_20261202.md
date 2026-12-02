# SA 自主需求/架构/验收基线 + 人类确认门

## 已实现

- `自主立项：<想法>`：
  - 优先调用 remote LLM 生成结构化 JSON；
  - 失败时确定性模板回退；
  - 生成 PRODUCT_SPEC / ARCHITECTURE / ACCEPTANCE / TASKS；
  - 文档标记草案，生成 16-hex 基线门（待人类确认）。
- `确认产品基线 <gate>`：
  - 只有人类显式确认后才写 BASELINE_APPROVED.json；
  - 未确认前 `自主验收` 被拒绝。
- `自主验收 <product>`：
  - 标准文档自动检查（README/SPEC/ARCH/ACCEPT/TASKS）；
  - LLM 验收路径归一化，避免假失败；
  - 生成最终验收门（pending_human_signoff）。
- `最终确认验收 <gate>`：
  - 只有自动验收通过后才能签署；
  - 写 FINAL_ACCEPTANCE_SIGNED.json。
- 修复本地 HTTP 代理导致 Vite dev server/HMR 误判。

## 真实证据

```text
自主立项：8.9s remote LLM，7 需求 / 7 验收 / 7 任务
基线门：pending → approved（人类确认）
自主验收：PASS，自动检查 + manual 待确认
最终签署：signed
Vite HMR：v1 → v2 PASS
```

## 验证

- pytest：979 passed / 1 skipped / 0 failed；
- dialogue eval：59/59 PASS；
- fast_gate：42/42 PASS；
- App 2.16.383，health=[]。

## 边界

- 需求/架构/验收由 SA 起草，但基线必须人类确认；
- 最终验收必须人类签署；
- 外部发布仍为阻断门；
- LLM 输出经结构化校验与路径归一化。

## 回滚

- 回滚：git revert 本提交 + 发布上一版；
- 基线/门文件保存在 dgtf_memory/product_gates，可删除。