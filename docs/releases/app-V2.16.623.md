# Meta-DGTF App V2.16.623

## 内容

把「子进程弹窗」一次性清干净：全仓 **128 个 Popen / 97 个文件**统一加窗口抑制，
并把扫描逻辑收敛成一份共享实现。

### 一、批量补齐窗口抑制（77 处）

2.16.621/622 已修门禁链、scheduler、sa_core、chat_orchestrator×4、agent_console。
这次把剩余 **69 个文件 / 77 处** 全部补齐（`dgtf_engine/sa/*`、`scripts/*`、
`scripts/local_model/*` 等）。

新增 `scripts/patch_popen_nowin.py`：tokenize 定位每个 `subprocess.Popen(...)`
实参区间，跳过已有 `creationflags`/`startupinfo` 的、跳过 `**kwargs`/`**kw`
星号展开的（强行补会重复关键字 → TypeError），其余在右括号前插入
`creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)`。

**幂等**：再跑一次列出「0 文件 / 0 处」。

### 二、扫描语义收敛（`scripts/_popen_scan.py`）

补丁工具与门禁判据都要判断「这个 Popen 有没有标志」——同一语义两处解析必然漂移，
故收敛为一份 `find_popen_calls()` / `scan_tree()`。

用 **tokenize 而非正则**，因此：
- 注释里的 `"subprocess.Popen"` 不算调用（初版按行正则制造过假阳性）
- 字符串里的字样也不算调用
- `**kwargs` 形态的回文件确认标志，不误判缺失

### 三、判据扩成全局（`tests_no_console_window.py`，6 项）

- 实测：`run_safe` 子进程 `GetConsoleWindow()==0`
- **全局静态**：97 文件 / 128 个 Popen，缺标志一律判红（原先只扫 5 个关键文件）
- 变异体自检：造一个缺标志的 Popen 必须被抓到；带标志的不许误判；
  字符串里的字样不算

实测：`全仓 Popen 均有窗口抑制 | 检查 97 文件 / 128 个 Popen`。

### 四、全量编译校验

改动涉及的 70+ 个 .py 全部 `py_compile` 通过（0 失败）。

### 门禁

- `fast_gate` **55 / 55**
- `全仓 Popen 均有窗口抑制`：0 缺失
- `patch_popen_nowin.py` 幂等：0 文件 / 0 处
