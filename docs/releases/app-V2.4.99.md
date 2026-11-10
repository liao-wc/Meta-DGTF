# App 2.4.99（2026-11-10，PATCH · V2导出）

## 主题

导出最近一次独立 V2 主链运行 JSON。

## 改动

- done 记录 window.__lastV2RunId
- 「V2导出」下载 v2main-<run_id>.json
- 无最近运行时弹窗输入 run_id

## 验证

- App.js 语法 PASS
- App 版本一致性 PASS
- E2E 8/8 PASS
