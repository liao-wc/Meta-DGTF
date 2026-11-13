# App V2.11.170 发布说明

日期：2026-11-14
主题：异步提交去除同步 watchdog 阻塞，APP UI 验收稳定通过

## 问题

async=true 虽然立即创建 run，但请求线程仍先执行：

_super_agent_watchdog_ensure()

该调用会被全局锁/DSH 拖慢，实测提交仍可能 60s+，浏览器超时。

## 修复

async=true 时：

- 不在请求线程执行 watchdog ensure；
- 请求立即返回 queued；
- 后台线程负责执行任务；
- 保留 90s 超时与独立 async_runs 状态文件。

## 验证

异步提交：

submit = 6.48s
ok = true
run_id = sa-44f66bf5a9

APP Selenium 实机单轮 UI 验收：

page.loaded                   PASS
draft.restored                PASS
click.super_agent_no_switch   PASS
turn1.output                  PASS
header.visible                PASS
content.no_runtime_group      PASS
screenshot.saved              PASS（67631B）

截图：outputs/super_agent_browser_check.png

## 未完成

两轮 UI 验收在高负载下仍超时；下一轮在稳定窗口复验。

版本号 2.11.169 → 2.11.170，缓存标记 2.11.170-async-fast。
