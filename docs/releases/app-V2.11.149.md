# App V2.11.149 发布说明

日期：2026-11-14
主题：最终回复元信息与单入口视图完善

## 改动

统一视图最终回复新增元信息行：

- 完成状态；
- 子会话数量；
- 耗时；
- 汇总来源；
- 复制回复；
- 查看/收起执行过程。

正文、元信息、来源、操作四层分离，主回复优先阅读。

## 验证

浏览器真实验收：

page.loaded = PASS
click.super_agent_no_switch = PASS
turn1.output = PASS
header.visible = PASS
turn2.preserved = PASS（turns=2, replies=2）
turn2.no_waiting = PASS
screenshot.saved = PASS（76528B）

版本号 2.11.148 → 2.11.149，缓存标记 2.11.149-turn-meta。
