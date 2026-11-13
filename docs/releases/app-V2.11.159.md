# App V2.11.159 发布说明

日期：2026-11-14
主题：对话时间显示

## 改动

- 用户气泡右下角显示发送时间 HH:MM；
- 最终回复元信息追加完成时间；
- 时间按本地时区显示，失败时静默省略。

## 验证

浏览器真实验收：

turn1.output = PASS（body 含 01:38）
content.no_runtime_group = PASS
turn2.preserved = PASS（turns=2, replies=2）
turn2.no_waiting = PASS
screenshot.saved = PASS（72577B）

版本号 2.11.158 → 2.11.159，缓存标记 2.11.159-chat-time。
