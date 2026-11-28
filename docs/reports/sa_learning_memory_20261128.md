# SA 记忆写入与检索验证（2026-11-28）

## 写入内容

向 `dgtf_memory/autonomy/memory.jsonl` 写入 5 条已验证的失败→修复经验：

1. Windows shell 执行：shell=True 落到 cmd.exe，PowerShell 命令必须用 powershell -Command。
2. 快计划上下文隔离：fast_plan 只看目标段，file_write 内容在上下文标记处截断。
3. 本地规划器：避免云端 402，使用本地 llama 35B，超时可配。
4. GoalStore 并发：多进程写前持 msvcrt 文件锁并重读。
5. 完成证据：巡检 shell rc=0 可验证；git diff 不能作为完成证据。

## 验证

- MemoryStore.record() 成功追加 5 条。
- MemoryStore.lessons(6) 可按时间倒序检索到全部 5 条。
- 记忆总量：493 → 498。

## 意义

这是 SA 的持久化 episodic memory：不是把经验写进一次性对话，而是落到本机记忆文件，后续自主循环可以检索复用。
