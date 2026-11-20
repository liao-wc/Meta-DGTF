# App V2.15.92（2026-11-20）

## 全局性能优化 Round 20（远程/局域网 JSON gzip）
- `_json` 对**非回环客户端**且 `Accept-Encoding: gzip`、响应 ≥16KB 时压缩
  （level 6）：手机/局域网访问时联网检索库 703KB → 约 200KB、知识库 730KB
  → 约 110KB、控制台 212KB → 约 30KB。
- 本机 127.0.0.1 请求**不压缩**，本地延迟保持不变（避免给回环加 CPU）。
- 压缩逻辑抽成 `_maybe_gzip_json()` 并单测：远程+gzip → 压缩；本机 / 不接受
  gzip → 原样。
- 响应头新增 `Content-Encoding` / `Vary: Accept-Encoding`（仅压缩时）。

## 验证
- 收尾跑 App 全检 / 系统检查 / fast_gate / perf gate。
