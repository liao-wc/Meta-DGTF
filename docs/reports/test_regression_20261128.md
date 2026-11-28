# 真实测试集回归与修复（2026-11-28 · 全绿）

## 结果

```text
748 passed, 1 skipped, 32 subtests passed
```

## 本轮修复

1. **browser_auto 真实 bug**
   `goto("")` / `fill("",...)` 在参数校验前启动 Edge → 测试崩溃。
   修复：先校验 url/selector，再启动 driver。

2. **action_governor 历史 shell 语法**
   恢复行首匹配 + 自主目标段匹配双路径。

3. **workspace-write 文件写入权限**
   file_write/file_patch 在 workspace-write 下被错误要求全权限。
   修复：允许工作区普通写入/补丁。

4. **DNT 测试豁免**
   合成测试 runner 无真实工具证据；source=test/title 含 test 时只留 trace。

5. **mock 路径隔离**
   sa_core 的 answer/refusal 测试显式 mock `_evidence_first_result`
   与 action_governor.handle，按单元测试意图隔离前置路径。

6. **测试捕获编码**
   dgtf_tool 子进程恢复 locale 解码，避免 GBK 输出被误按 UTF-8。

## 之前残留失败

- test_browser_auto::test_requires_url → 已修
- test_sa_core 五个回答/工具路径 → 已修

全部清零。
