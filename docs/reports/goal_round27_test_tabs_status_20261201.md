# 目标第27轮：测试标签闭环可观测

- 新增 /api/sa/test-tabs/status。
- 只读 dgtf_memory/test_tabs 回执，汇总 ok/failed/remaining。
- 不枚举、不关闭任何用户标签。
- App 2.16.228。
## 真实 owned tab 验证

- TestTabGuard 打开 example.com tab_id=1。
- 只关闭 own tab，receipt tabtest-ed68806f39，ok=true，remaining=[]。
- /api/sa/test-tabs/status 可读到 receipt。

