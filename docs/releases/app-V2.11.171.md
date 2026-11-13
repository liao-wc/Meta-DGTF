# App V2.11.171 发布说明

日期：2026-11-14
主题：首屏 pending 入口 3 秒超时

## 问题

首次发送前会等待：

resolvePendingEntryServer()

该 App/DSH 入口调用在高负载下可能长时间不返回，导致首次发送卡死，浏览器首轮就超时。

## 修复

startRun 首屏入口改为竞速：

- resolvePendingEntryServer()；
- 3000ms 定时器返回 null；
- 超时后继续发送，不阻塞首轮。

## 验证

APP Selenium 实机单轮 UI 验收：

page.loaded                   PASS
draft.restored                PASS
click.super_agent_no_switch   PASS
turn1.output                  PASS
header.visible                PASS
content.no_runtime_group      PASS
screenshot.saved              PASS（67990B）

输出：你好 / 04:29 / 你好！我在，有什么可以帮你的吗？

两轮验收在共享高负载下仍会首轮超时，未虚报通过。

版本号 2.11.170 → 2.11.171，缓存标记 2.11.171-entry-timeout。
