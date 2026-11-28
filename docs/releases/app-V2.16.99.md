# App V2.16.99（2026-11-24）

## 修复长期记忆检索读错文件
- memory_search 之前读不存在的 facts.json，只搜到计划，没搜到 159 条长期事实。
- 改读 learning_facts.json，并按 domain/value/evidence 结构检索。
- 增加中文/英文别名：硬件→hardware、显卡→gpu、抖音→douyin 等。
- “硬件 GPU”从 0 条变为 24 条。