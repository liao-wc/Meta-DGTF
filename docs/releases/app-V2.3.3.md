# App V2.3.3 发布说明（2026-11-04）

> 类型：PATCH（读数台显示保真门禁时间与盲评状态）。引擎 V2.3.0 不变。

## 1. 保真闭环可见

- `/api/dashboard.fidelity` 新增 `gate`：最近保真门禁 ts/ok/pass/fail/检查项；
- 新增 `review`：外部盲评状态（pending 或 scored+n+mean）；
- “初衷保真”卡追加：门禁 4/4 PASS · 时间 · 盲评 pending；
- 门禁/盲评状态不再只存在于命令行证据。

## 2. 验证

- App selftest 481/0（fidelity.gate/review 契约扩展）；
- 发布预检已含 fidelity_gate 与 P4c 证据新鲜度。

## 3. 边界

- 盲评 pending 表示“尚未完成外部语义评分”，不是通过；
- C12 仍 partial，C4–C7 仍 speculative。
