# Meta-DGTF App V2.16.618

## 内容

阶段五折中方案：单模型 + **并行工具调用**。不是并行模型实例——6GB 显存只够一个 35B，
并发的是只读工具 I/O，不碰显存。

### 盘点结论：并行执行此前已存在，但无判据

`autonomous.py` 主循环内联了一段 ThreadPoolExecutor，并发跑 `list_files` /
`read_file` / `search_text`。问题是：
- 白名单硬编码在函数体里，没有判据覆盖这条分支；
- 子 Agent 循环仍是串行；
- 「能不能真并发」从未被验证。

所以本轮不是从零实现，而是**提取共享实现 + 加判据 + 消掉硬编码**。

### 新增（`dgtf_engine/sa/parallel_tools.py`）

- `SAFE_PARALLEL_TOOLS`：只读白名单，仅 `list_files` / `read_file` / `search_text`；
  写/删/命令/委托一律不在此列
- `partition_calls()`：按白名单分成（可并发，需串行），各自保序
- `run_parallel()`：真实 ThreadPoolExecutor，按 call_id 回填结果（与完成顺序无关），
  单工具异常转结构化错误不扩散；空/单条不建线程池
- `merge_results()`：按原调用顺序产出，并发查表、串行就地执行
- `stats()`：并发审计数据，不泄露结果正文

主循环原有内联代码已替换为共享模块调用，白名单单一来源（`safe_parallel` 内联残留 0）。

### 为什么不并发子 Agent 的工具

`WorkspaceTools.call` 操作共享缓存字典 `_tool_cache`，**不是线程安全的**。
贸然并发会引入竞态。扩大风险面不如守住正确——子 Agent 保持串行，原因已写入模块注释。

### 判据（`scripts/tests_tool_parallel.py`，24 项）

- 白名单边界：危险工具（write_file/delete_file/run_shell/delegate 等）均不并发
- 分片保序、空/单条不建线程池
- **真并发**：三调用共享 `threading.Barrier(3)`，串行会超时；实测墙钟 0.022s
- 异常隔离：一个抛 RuntimeError 不影响另外两个
- merge 保序、串行不重复执行、stats 计数

### 验证

- `fast_gate` **50 / 50**（新增 `tool_parallel` 第 50 项）
- `tests_tool_parallel` **24 / 24**
