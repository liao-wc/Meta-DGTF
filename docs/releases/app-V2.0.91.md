# App V2.0.91 发布说明

发布日期：2026-11-01

上一版：App 2.0.90

## 主题

修复 activity 轮询被 DSH 自动拉起阻塞。

## 根因

- activity → dsh-current-asof → ensure_dsh_web_base(auto_start=True)。
- 端口发现失败时同步等待 GUI 拉起最多 15s，API 被阻塞 20s。

## 修复

- 请求路径只发现端口，不自动拉起。
- 端口发现结果含失败缓存 10s。
- 自动拉起仍由后台 watchdog 负责。

## 验证

- App 全方位检查
- App 版本一致性
- App selftest
- fast_gate

## 静态缓存

2.0.91-activityfast
