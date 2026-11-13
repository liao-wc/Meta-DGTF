# App V2.11.73 发布说明

日期：2026-11-13
主题：修复 DSH 本对话读取超时

## 问题

- DSH 当前会话已到 2517 轮，整段读取需要 13–28 秒；
- 前端 /api/dsh/current/events 超时只有 15 秒，导致显示“读取失败 / 读取超时”。

## 改动

- 前端 DSH 整段读取超时从 15 秒提高到 60 秒；
- 后端整段会话事件缓存 TTL 从 0.2 秒提高到 3 秒，减少重复全量扫描；
- 版本号 2.11.72 → 2.11.73，缓存标记 2.11.73-dsh-read。

## 验证

- 重启后实测 /api/dsh/current/events?full=1&limit=300：
  - 第一次 13.33s，300 条事件；
  - 第二次约 3.49s；
  - 均在 60 秒前端超时内；
- python -m py_compile server.py PASS；
- node --check app.js PASS。
