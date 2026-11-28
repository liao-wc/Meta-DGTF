# 20 分钟联网稳定性（2026-11-29）

脚本：`scripts/internet_stability.py 20 40`

## 结果

```text
ok：true
samples：29
ok_samples：29
avg_direct_ms：765.2
avg_app_mcp_ms：1998.1
```

## 采样内容

```text
每 40 秒：
1. 直连 GET https://example.com → 200
2. App SA → MCP desktop_shell → curl.exe -I example.com → 200 OK
```

## 尾部样本

```text
02:30:58 direct 200 / 937ms；app_mcp done / 1521ms
02:31:40 direct 200 / 650ms；app_mcp done / 1575ms
02:32:23 direct 200 / 653ms；app_mcp done / 1584ms
```

## 结论

```text
20 分钟内外网调用 0 失败，
App 内 SA 经 MCP 访问外网稳定。
```