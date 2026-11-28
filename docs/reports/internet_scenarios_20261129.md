# 互联网场景扩展验收（2026-11-29）

脚本：`scripts/internet_scenarios.py`
证据：`docs/reports/internet_scenarios_20261129.json`

## 1. 联网搜索（App SA 原生 search）

```text
task：搜索 Meta-DGTF 道生三阶模型
status：done，backend sa_core
返回 5 条证据（GitHub 等）
```

## 2. 外部 API 调用（App SA → MCP → httpbin）

```text
curl.exe -s https://httpbin.org/get
→ ok true
→ origin：2409:8a5c:1413:be70:754b:2357:ac7a:6191
→ url：https://httpbin.org/get
```

## 3. 文件下载（App SA → MCP）

```text
curl.exe -s -o tmp/internet_download.html https://example.com
→ ok true
→ 文件 577 bytes
```

## 总结

```text
search：ok
api：ok
download：ok
总 ok：true
```