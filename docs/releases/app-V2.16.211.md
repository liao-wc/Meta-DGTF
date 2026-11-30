# Meta-DGTF App V2.16.211（2026-11-30）

## 巡检修复：DSH 忙不再伪装成 500

### dgtf_app/server.py · /api/dsh/current/status
- 现象：UI 自动化回归在「无浏览器 SEVERE 错误」一项判红，控制台实测
  `https://127.0.0.1:8765/api/dsh/current/status — 500 (Internal Server Error)`，
  响应体为 `{"ok": false, "error": "dsh_rpc_busy: client queue timeout"}`。
- 根因：DSH RPC 客户端改为单飞 + 超时熔断（2.16.208）后，「忙」是**可重试的瞬时状态**，
  但该端点把所有异常一律映射成 HTTP 500。浏览器把非 2xx 记为 console SEVERE，
  于是巡检门禁把「RPC 忙」当成「服务坏了」。
- 修复：`dsh_rpc_busy` 按降级语义返回 **200** +
  `{"ok": false, "degraded": "dsh_rpc_busy", "retry_after_s": 1, ...}`，
  前端轮询下一跳自愈；其它异常仍返回 500，不掩盖真错误。
- 影响面：仅「忙」这一条异常分支的状态码与 schema 增加字段；正常返回不变。

### 同轮次其他修复（见 app-V2.16.209 / app-V2.16.210）
- `tsa_autostart.py` taskkill 解码加固；`hybrid_delivery_check.py` D8 增加时长/阈值门禁；
- `_serve_static` 静态资源瞬时占用短重试 + 503 兜底；
- `scripts/app_release.py` 发版时自动同步「能力矩阵 / 动态配置总览 / 项目状态快照」的当前版本号，
  不再每次发版弄红 fast_gate 的 `snapshot_numbers`。

### 验证
- 复现后修复：同一 URL 连续 3 次返回 200 + degraded=dsh_rpc_busy（不再 500）。
- `py_compile dgtf_app/server.py` ok；`scripts/app_version_check.py` PASS。
