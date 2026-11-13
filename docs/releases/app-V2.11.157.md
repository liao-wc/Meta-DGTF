# App V2.11.157 发布说明

日期：2026-11-14
主题：发送草稿持久化

## 改动

- 输入框内容实时保存到：

  localStorage.dgtf_question_draft

- 页面刷新/重开后自动恢复未发送草稿；
- 正式提交成功后清除草稿；
- 避免长消息误刷新丢失。

## 验证

浏览器真实验收新增：

draft.restored = PASS

同时保留：

page.loaded / turn1.output / header.visible /
turn2.preserved / turn2.no_waiting / screenshot.saved 全 PASS

截图：71268B

版本号 2.11.156 → 2.11.157，缓存标记 2.11.157-draft。
