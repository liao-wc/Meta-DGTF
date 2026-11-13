# App V2.11.158 发布说明

日期：2026-11-14
主题：团队来源可展开子会话摘要

## 改动

- 团队成功行 sources 增加：

  answer_preview = 子会话答案前500字

- 统一视图来源改为可点击 chip：

  汇总来源：[子1] [子2] [子3]

- 点击 chip 展开该子会话答案摘要，再次点击收起；
- 默认仍保持单一入口，不把子会话细节铺满主视图。

## 验证

浏览器真实验收：

turn2.preserved = PASS（turns=2, replies=2）
turn2.no_waiting = PASS
screenshot.saved = PASS（71536B）

版本号 2.11.157 → 2.11.158，缓存标记 2.11.158-source-expand。
