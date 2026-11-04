# App V2.3.4 发布说明（2026-11-04）

> 类型：PATCH（读数台显示 5/5 保真门禁与 I6 历史隔离）。引擎 V2.3.0 不变。

## 1. 保真闭环补齐

- `/api/dashboard.fidelity` 新增 `quarantine`：I6 历史缺口条数与隔离策略；
- “初衷保真”卡显示：门禁 5/5、盲评 pending、I6 隔离 26 条；
- 历史缺口只隔离/标注，不改写历史产物。

## 2. 验证

- App selftest 481/0；
- 发布预检含 fidelity_gate（5/5）与 P4c 证据新鲜度。

## 3. 边界

- I6 隔离 26 条是历史事实，不是修复；
- C12 仍 partial，C20 refuted。
