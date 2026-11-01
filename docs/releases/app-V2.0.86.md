# App V2.0.86 发布说明

发布日期：2026-11-01

上一版：App 2.0.85

## 主题

降低 App 首屏与轮询延迟。

## 改动

- DSH Web 地址探测：5s 正缓存 + 0.45s 快速失败。
- activity / dsh-current-asof 2s 缓存。
- 修正 dsh_web_url.txt 到当前端口。
- 只保留一个 App server 进程，避免旧进程掩盖修复。

## 实测

| 接口 | 优化前 | 优化后 |
|---|---:|---:|
| /api/status/activity | 9.3s | 0.02~0.27s |
| /api/dsh/current/messages | 9.3s / 502 | 0.57s / 200 |
| /api/status/sidebar | 0.23s | 0.18s |

## 验证

- App 全方位检查
- App 版本一致性
- App selftest
- fast_gate
- V2 tests

## 静态缓存

`2.0.86-latency`
