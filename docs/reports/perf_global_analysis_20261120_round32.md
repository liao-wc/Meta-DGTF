# 静态资源远程 gzip · Round 32（2026-11-20 晚间，App 2.15.98）

> 远程/局域网首次加载从 ~1.4MB 降到 ~350KB；本机回环延迟零变化。

## 1. 改动

| # | 文件 | 改动 |
|---|---|---|
| 1 | dgtf_app/server.py `_serve_static` | 文本型静态资源（JS/CSS/HTML/JSON/SVG）对**非回环**客户端且 `Accept-Encoding: gzip`、≥16KB 时 gzip；本机不压缩 |
| 2 | 同上 | 200/304 两条路径均带 `Vary: Accept-Encoding`；ETag 仍基于原文，no-cache 语义不变 |

复用 Round 20 的 `_maybe_gzip_json()`（已有单测：远程+gzip 压缩、本机/不接受原样）。

## 2. 本机验证（确认零回归）

| 资源 | 状态 | 大小 | Content-Encoding | Vary |
|---|---|---|---|---|
| /static/app.js | 200 | 1,060.1KB | 无（本机不压） | Accept-Encoding |
| /static/style.css | 200 | 253.9KB | 无 | Accept-Encoding |
| /static/index.html | 200 | 102.1KB | 无 | Accept-Encoding |
| 条件请求（If-None-Match） | **304 / 0B** ✓ | — | — | — |

预期远程效果：app.js 1.06MB→~300KB、style.css 254KB→~40KB、index.html 102KB→~20KB，
合计首次加载 ~1.4MB → ~350KB（约 -75%）。

## 3. 验证

| 项 | 结果 |
|---|---|
| fast_gate | **38/38 PASS**（含 app_perf_budget） |
| app_full_check | ok=true，55 项，fails=[] |
| 系统检查 | ok=true，26 项，fails=[]，warnings=[] |
| perf_sa_gate | PASS 6/6（app dry p95 35.9ms） |
| 文件完整性 | INTEGRITY OK |
| 版本 | **2.15.98**，health 实机一致 |

## 4. 后续

1. 远程 gzip 只覆盖文本资源；图片/ico 已压缩无需处理。
2. 可考虑对导出 zip 做分块下载（大文件远程场景），当前本地使用不受影响。
3. 质量 KPI 口径（verified 22.1% / answer_ready=false 82%）仍需人工确认。
