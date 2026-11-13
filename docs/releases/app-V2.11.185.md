# App V2.11.185 发布说明

日期：2026-11-14
主题：经验记忆质量评分与查询 API

## 改动

experience journal：

- 记录新增 quality：
  - done +0.5；
  - final 非空 +0.2；
  - final ≥80字 +0.2；
  - 无 error +0.1；
- 召回评分：

  词项重叠 × (0.5 + quality)

- 新增 stats：
  - total / done / error / avg_quality / high_quality；
- 新增 API：

  GET /api/super_agent/experience?q=&limit=

## 验证

experience 单元：

experience.quality     PASS
experience.stats       PASS
record/dedupe/recall/prompt/no_false_hit 全 PASS

experience_api：

experience_api.ok      PASS
experience_api.stats   PASS
experience_api.items   PASS
experience_api.query   PASS

实测：

total = 73
done = 64
error = 9
avg_quality = 0.797
high_quality = 64

门禁新增 experience_api，扩为 30 套。

版本号 2.11.184 → 2.11.185，缓存标记 2.11.185-experience-quality。
