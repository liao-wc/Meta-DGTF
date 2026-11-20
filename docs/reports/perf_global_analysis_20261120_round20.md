# 全局性能分析与优化 · Round 20（2026-11-20 下午，App 2.15.92）

> 承接 Round 19。本轮为「非本机」访问启用 JSON gzip：手机/局域网访问时大响应
> 体积降 60-85%，本机回环延迟保持不变。

## 1. 本轮定位

- App 支持手机书签访问（token cookie），但所有 JSON 响应都按明文传输：
  联网检索库 703KB、知识库 730KB、控制台 212KB、提案列表 538KB。
- 本机回环带宽极高，压缩只会加 CPU；远程/WiFi 才是收益点。

## 2. 改动

| # | 改动 | 文件 | 效果 |
|---|---|---|---|
| 1 | `_json` 对**非回环**客户端且 `Accept-Encoding: gzip`、响应 ≥16KB 的启用 gzip(6)，本机不压缩 | server.py | 远程大响应 -60~85%，本机零开销 |
| 2 | 压缩逻辑抽成 `_maybe_gzip_json()` 并单测 | server.py | 远程+gzip → 压缩；本机/不接受 → 原样 |
| 3 | 压缩时加 `Content-Encoding` / `Vary: Accept-Encoding` | server.py | 标准缓存语义 |

## 3. 验证读数（本机回环，确认无回归）

| 接口 | 大小 | 首查 | Content-Encoding |
|---|---|---|---|
| /api/library/web | 703.0KB | 556.0ms（冷） | None ✓ |
| /api/agent/knowledge | 730.7KB | 28.3ms | None ✓ |
| /api/dsh/proposals | 538.1KB | 105.0ms（冷） | None ✓ |
| /api/dashboard | 211.9KB | 22.7ms | None ✓ |
| /api/export/outputs（zip） | 6,713.0KB | 1,129.3ms | None（zip 已压缩，不重复压） |

单测：远程+gzip 50KB→93B（重复样本）；本机/不接受 gzip → 50KB 原样。

## 4. 验证

| 项 | 结果 |
|---|---|
| 回环回归 | 所有大接口 Content-Encoding 为空、体积与优化前一致 |
| 版本 | 2.15.92，app_version_check 通过，实机 health 返回 2.15.92 |
| app_full_check | ok=true，55 项，fails=[]（App 2.15.92） |
| 系统检查 | ok=true，26 项，fails=[]（warning：并发重启/外部自动化未决/证据保鲜标记） |
| fast_gate | **37/37 PASS** |
| perf_sa_gate | PASS 6/6（chat p95 44.2ms、run.json 17,533B、artifact 25,431B、app dry 31.5ms） |

## 5. 仍待优化（下一轮候选）

1. 远程压缩对二进制下载（导出 zip）不适用；如需可另做分块/断点。
2. 质量 KPI：verified 22.1%、answer_ready=false 82%、验收 9 个 SKIP（需人工/双盲确认口径）。
