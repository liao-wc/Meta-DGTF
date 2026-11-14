# App V2.11.221 发布说明

日期：2026-11-14
主题：后台循环降频（运行期 CPU 竞争治理）

## 改动

- `_super_agent_guard_loop` 间隔 10s → **30s**（guard tick / goal 执行 / sa_eml / DSH 巡检）；
- `_super_agent_watchdog_loop` 间隔 12s → **30s**；
- 背景：并发会话下后台循环与请求线程抢 CPU/GIL，实测 `/api/super_agent/unified/timeline` 响应被拖到 19s；
- 版本 2.11.220 → 2.11.221。

## 验证

- `py_compile` 通过；待重启后复测 API 响应时延与 CPU 占用。
