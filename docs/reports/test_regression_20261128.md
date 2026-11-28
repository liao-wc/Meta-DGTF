# 真实测试集回归与修复（2026-11-28 · 最新）

## 结果

```text
753 passed, 1 skipped, 32 subtests passed
```

## 新增覆盖

- test_two_step.py：3 项（两步执行谓词）
- test_overwrite.py：2 项（full-access 覆盖 / workspace-write 审批）

## 近期关键修复

- 全权限工作区覆盖写降级为 write；file_delete 等仍审批。
- classify 按 ctx.root 重新判定相对路径存在性，关闭审批绕过。
- 目标内两步执行：只读后继续写/改/运行。
- DNT layer_runtime fail-closed、传参修正、L3/L0/L1/L2/L8/L10 运行时证据。

## 复验

```text
pytest dgtf_super_agent/tests -q
→ 753 passed / 1 skipped
```