# Meta-DGTF App V2.16.210（2026-11-30）

## 巡检修复：静态资源瞬时占用不再 500

### dgtf_app/server.py · _serve_static
- 现象：`dgtf_memory/chief_app_err.log` 实测 `PermissionError: [Errno 13] Permission denied: 'dgtf_app/static/app.js'`，
  整个静态请求抛 traceback（`target.read_bytes()`），浏览器侧表现为断连/500。
- 根因：发布与自动修复用 «临时文件 + os.replace» 原子替换重写 app.js / style.css；Windows 上替换瞬间
  旧句柄被占用，读取方会撞共享冲突。窗口是毫秒级，但并发请求会稳定踩中（本轮 21:5x 发布 2.16.209 时复现）。
- 修复：读取失败时在 30/60/90ms 内短重试；4 次仍失败则返回 `503 {"error":"static temporarily unavailable"}`
  + `Retry-After: 1`，不再让异常穿透请求处理。
- 影响面：只影响静态资源异常路径；正常路径零开销（首次读取即成功），ETag/304/gzip 逻辑不变。

### 验证
- `py_compile dgtf_app/server.py` ok。
- `scripts/app_release.py --version 2.16.210` → RELEASE READY（app_version_check / README 数字检查 PASS）。
- `scripts/file_integrity_check.py` → bad=0。
- 与 2.16.209 合并生效：tsa_autostart taskkill 解码加固 + hybrid D8 时长/阈值门禁（见 app-V2.16.209.md）。
