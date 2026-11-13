# App V2.11.147 发布说明

日期：2026-11-14
主题：对话视图可读性与操作优化

## 改动

- 本地接管视图不再整体替换 body：
  - 保留历史用户气泡与轮次；
- 最终回复：
  - 左对齐（原居中不适合长答案）；
  - 汇总来源独立样式；
  - 增加“复制回复”按钮；
  - 增加“查看/收起执行过程”按钮；
- 主回复、来源、执行过程分层显示。

## 验证

浏览器真实验收：

page.loaded = PASS
click.super_agent_no_switch = PASS
turn1.output = PASS
header.visible = PASS
turn2.preserved = PASS（turns=2, replies=2）
turn2.no_waiting = PASS
screenshot.saved = PASS

截图：

outputs/super_agent_browser_check.png

版本号 2.11.146 → 2.11.147，缓存标记 2.11.147-chat-view-polish。
