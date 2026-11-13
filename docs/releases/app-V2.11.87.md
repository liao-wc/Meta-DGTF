# App V2.11.87 发布说明

日期：2026-11-13
主题：Super Agent 真实浏览器回归

## 改动

- 新增 scripts/super_agent_browser_check.py；
- 使用 Selenium + Microsoft Edge headless；
- 覆盖：
  - App 首屏加载；
  - 点击 Super Agent 不立即切换视图；
  - 发送消息后展开统一视图并出现输出；
  - 头部恢复显示；
  - 无“运行输出”分组；
  - 无“等待执行过程”占位；
  - 连续两次“你好”保留两个 turn 和两个回复；
  - 自动保存截图 outputs/super_agent_browser_check.png。
- 版本号 2.11.86 → 2.11.87，缓存标记 2.11.87-browser-regression。

## 验证

super_agent_browser_check.py 全部 PASS：

- page.loaded
- click.super_agent_no_switch
- turn1.output = 你好 / 你好！我在，有什么可以帮你的吗？
- header.visible
- content.no_runtime_group
- turn2.preserved: turns=2, replies=2
- turn2.no_waiting
- screenshot.saved（104 KB）
