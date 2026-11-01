# App V2.0.88 发布说明

发布日期：2026-11-01

上一版：App 2.0.87

## 主题

DSH Web 自动拉起与端口自愈。

## 改动

- 通过 netstat + tasklist 发现 DeepSeek Harness 实际监听端口。
- 没有可用端口时自动启动 DeepSeek Harness GUI。
- 成功后自动更新 dgtf_memory/dsh_web_url.txt。
- 后台 30s 端口守护，GUI 换端口可自动恢复。
- 保留 5s 正缓存与快速失败。

## 验证

- App 全方位检查
- App 版本一致性
- App selftest
- fast_gate

## 静态缓存

`2.0.88-dshauto`
