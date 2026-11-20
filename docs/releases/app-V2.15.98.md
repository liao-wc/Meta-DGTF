# App V2.15.98（2026-11-20）

## 全局性能优化 Round 32（静态资源远程 gzip）
- 静态文本资源（app.js 1.06MB / style.css 254KB / index.html 102KB）此前始终明文
  传输。现在对**非回环**客户端且 `Accept-Encoding: gzip` 时压缩（≥16KB），
  首次加载 1.4MB → 约 350KB；本机回环不压缩，本地延迟零变化。
- 304 条件请求路径与 200 路径都带 `Vary: Accept-Encoding`，缓存语义正确。
- ETag 仍基于原文，no-cache 语义不变（文件改动后浏览器立即拿到新版本）。

## 验证
- 本机实测：/static/app.js 等仍无 Content-Encoding、体积不变；
  `_maybe_gzip_json` 远程路径单测已覆盖（Round 20）。
- 收尾跑 app_full_check / 系统检查 / fast_gate / perf gate。
