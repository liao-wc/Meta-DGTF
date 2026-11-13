# App V2.11.160 发布说明

日期：2026-11-14
主题：团队视图字段纯函数化与来源验收

## 改动

- 新增 dgtf_app/team_sources.py：
  - apply_team_view(out, row)；
  - 统一复制 children/sources/children_done/elapsed_s；
- unified 团队状态统一调用该纯函数；
- 新增 team_sources 单元验收：
  - children_done；
  - sources；
  - answer_preview；
  - elapsed_s；
  - final 保留；
- 全量门禁扩为 25 套。

## 验证

team_sources：

team_sources.children = PASS
team_sources.sources = PASS
team_sources.preview = PASS
team_sources.elapsed = PASS
team_sources.keep_final = PASS

版本号 2.11.159 → 2.11.160，缓存标记 2.11.160-team-sources-unit。
