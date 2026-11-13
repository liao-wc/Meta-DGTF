# App V2.11.146 发布说明

日期：2026-11-14
主题：对话发送与视图显示优化（参考官方 Super-Agent）

## 背景

DeepSeek 官方 dsh-superagent 的设计要点：

- 单一对话入口隐藏多个执行会话；
- 结果回原对话；
- 人类只在需要时介入。

本项目统一视图此前存在问题：

- 新任务会清空 runlog-body，历史轮次丢失；
- 最终回复没有显示子会话来源；
- 双击/重复回车可能重复提交。

## 改动

- 统一视图只追加，不再清空历史轮次；
- 主会话提交增加 __saSendingTask 防重复锁；
- 最终回复下方显示：

  汇总来源：子1 / 子2 / 子3

- 保留子会话过程时间线，但主回复与来源分层展示。

## 验证

浏览器真实验收：

page.loaded = PASS
click.super_agent_no_switch = PASS
turn1.output = PASS
header.visible = PASS
turn2.preserved = PASS（turns=3, replies=2）
turn2.no_waiting = PASS
screenshot.saved = PASS

版本号 2.11.145 → 2.11.146，缓存标记 2.11.146-chat-view。
