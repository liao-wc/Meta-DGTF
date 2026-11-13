# App V2.11.148 发布说明

日期：2026-11-14
主题：回复 Markdown 渲染与用户气泡去重修正

## 改动

- 最终回复轻量 Markdown 渲染：
  - 代码块 → pre/code；
  - 标题行 → sa-md-h；
  - 代码块独立背景与滚动；
- 用户气泡去重修正：
  - 不再按“相同文本 + 4秒”误删连续用户消息；
  - 发送时先插入气泡，统一运行状态不再重复插入；
  - 两条相同的“你好”均保留。

## 验证

浏览器真实验收：

page.loaded = PASS
click.super_agent_no_switch = PASS
turn1.output = PASS
header.visible = PASS
turn2.preserved = PASS（turns=3, replies=2）
turn2.no_waiting = PASS
screenshot.saved = PASS（82460B）

版本号 2.11.147 → 2.11.148，缓存标记 2.11.148-answer-md。
