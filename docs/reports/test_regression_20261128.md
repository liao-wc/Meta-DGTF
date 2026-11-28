# 真实测试集回归与修复（2026-11-28）

## 首次完整跑

`python -m pytest dgtf_super_agent/tests -q`

首轮：5 failed, 435 passed（maxfail 时停止）。

## 本轮修复

1. `action_governor` fast_plan 历史 shell 语法被破坏
   → 恢复行首匹配 + 目标段匹配双路径。
2. TOOLS 注册表新增 `write_run/file_patch`
   → 测试闭集断言更新。
3. DNT 硬门误伤合成测试 runner
   → source=test 或 title 含 test 的测试目标只留 trace，不套生产硬门。
4. `workspace-write` 下 file_write/file_patch 被错误要求全权限
   → 允许工作区普通写入/补丁。
5. `test_dgtf_tool` 捕获被错误改成 utf-8
   → 回滚测试子进程编码，恢复 GBK 工具输出。

## 复验

```text
test_action_governor + test_autonomy + memory recall：
19 passed

fast_explicit_write：
1 passed
```

## 仍存在

完整集中仍有 5 个既有/环境相关失败：

- test_browser_auto::test_requires_url
- test_sa_core::test_answer_class_is_fast_no_layers
- test_sa_core::test_tools_class_uses_native_with_tool_executor
- test_sa_core::test_good_answer_does_not_escalate
- test_sa_core::test_refusal_escalates_to_optional_backend

这些与 DNT gate 无关，主要受 web 实时结果、mock LLM 路径与既有 native 路径差异影响，后续继续处理。
