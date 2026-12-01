# Meta-DGTF App V2.16.300（2026-12-01）

## 巡检修复：任务日志读取不再因空路径读到目录而抛异常

### 现象（chief_app_err.log 实测）
```
File "dgtf_app\server.py", line 26372, in do_GET
    r = runner.read_log(m.group(1), off, mode)
File "dgtf_app\engine_runner.py", line 1403, in read_log
    data = path.read_bytes()
PermissionError: [Errno 13] Permission denied: '.'
```
HTTP 处理线程被整段 traceback 打断，前端拿到断连/500。

### 根因
`read_log()` 只判断 `path.exists()`。当任务记录的 `log` 字段为空（新建/恢复的任务还没落日志路径）时，
`Path("") == "."`，而 **当前工作目录必然存在**，于是 `exists()` 为真 → `read_bytes()` 读目录 →
Windows 抛 `PermissionError: '.'`。

### 修复
- `dgtf_app/engine_runner.py`：先取 `str(task.get("log") or "").strip()`，空值直接返回「暂无日志」空结构；
  非空时要求 `path.is_file()`（目录、设备、通配一律按无日志处理），不再进入 `stat/read_bytes`。
- 影响面：仅异常路径；正常任务日志读取逻辑（raw / filtered / 增量 offset）不变。

### 验证
- `py_compile dgtf_app/engine_runner.py` 通过。
- `scripts/app_version_check.py` 13/13 PASS（2.16.300）。
- 复现路径：`GET /api/task/log?id=<空log任务>` → 返回空日志结构，不再抛 PermissionError。
