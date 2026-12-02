# AGI 生态闭环 · 第 9 轮：研究驱动的栈兼容门

## 新增

- `_delivery_stack_check`：
  - 支持：Vite+React+TS、Python stdlib API；
  - 不支持：Vue/Svelte/Angular/Next/Nuxt/Django/Flask/FastAPI；
  - 检测到不支持栈 → 显式失败 `unsupported_stack`，不静默交付错误栈；
  - 返回支持的替代方案；
- 交付失败自动给出 `失败修复 projects/<name>` 入口；
- 测试覆盖 Vue 拒绝与 React 通过。

## 验证

```text
test_delivery_stack_check_gate PASS
test_autonomous_delivery_v1 PASS
```

## 说明

本轮不重启 App，保留 guard 冷却；代码已提交，下次发布/重启生效。