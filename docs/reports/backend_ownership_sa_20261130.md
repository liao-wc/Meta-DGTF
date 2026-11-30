# 执行后端身份统一归属 SA（2026-11-30）

## 改动

- BackendPort 统一字段：owner=SA，managed_by=sa，identity=SA/<name>。
- plan() 增加 ownership 映射（含显式后端、dry-run、视觉链）。
- dispatch() 的每次 attempt、成功/失败结果都带 owner/managed_by/identity。
- 新增 backend_ownership() 与 GET /api/sa/backends 清单。
- DSH 隔离会话创建时也登记到 SA 外部会话注册表。

## 覆盖

所有注册后端：actions/engine/mission/local/DSH/remote/WorkBuddy/网页版等，
身份均为 SA，不再有独立归属的执行后端。

## 测试

- test_backend_ownership.py：2 passed
- test_executor_permission.py：6 passed
