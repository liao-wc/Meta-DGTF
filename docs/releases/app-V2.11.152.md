# App V2.11.152 发布说明

日期：2026-11-14
主题：单入口视图自动收起与智能跟随

## 改动

- 新轮次出现时：
  - 自动收起旧轮次的执行过程；
  - 只保留旧轮次答案与元信息；
  - 需要时点“查看执行过程”展开；
- 回复更新智能跟随：
  - 用户接近底部时自动滚动；
  - 用户上翻阅读历史时不打断。

## 验证

浏览器真实验收：

page.loaded = PASS
turn1.output = PASS
header.visible = PASS
content.no_runtime_group = PASS
turn2.preserved = PASS（turns=2, replies=2）
turn2.no_waiting = PASS
screenshot.saved = PASS（73408B）

版本号 2.11.151 → 2.11.152，缓存标记 2.11.152-view-fold。
