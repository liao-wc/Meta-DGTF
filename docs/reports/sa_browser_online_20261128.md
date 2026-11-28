# SA Headless 浏览器上网（2026-11-28）

## 问题

```text
Edge 158.0.4370.45
缓存驱动 156/157 不匹配
有头模式与默认 headless 均崩溃
```

## 修复

```text
下载匹配 msedgedriver 158 到 tools/edgedriver158
browser_auto 默认 headless（DGTF_BROWSER_HEADLESS 可关）
优先使用 bundled driver
```

## 实测

```text
goto https://example.com
title：Example Domain
url：https://example.com/
snapshot text：示例域名说明 + Learn more
links：[{'text':'Learn more','href':'https://iana.org/...'}]
close：ok
```

## 意义

SA 的在线眼睛恢复：可以打开网页、读取标题/正文/链接。