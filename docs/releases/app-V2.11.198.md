# App V2.11.198 发布说明

日期：2026-11-14
主题：CADF 灰度裁剪模块（默认关闭）

## 改动

新增：

dgtf_app/context_pruning.py

- 按查询词项选择相关行；
- 保留事实/结论/依据类行的小先验；
- 输出不超过 max_chars；
- 短文本原样返回。

配置：

dgtf_memory/cadf_config.json

默认：

enabled=false
max_chars=4000
note=开启前必须有30题A/B与人工盲评证据，保留baseline对照与回滚

接入：

- 团队综合仅在 enabled=true 时裁剪子答案后交给 unify；
- 默认关闭，行为不变；
- 新增 GET /api/super_agent/cadf 查看状态。

## 验证

cadf_pruning：

cadf.config_shape        PASS
cadf.default_off         PASS
cadf.retain_relevant     PASS
cadf.size_bound          PASS
cadf.passthrough         PASS
cadf.relevance_filtered  PASS

门禁新增 cadf_pruning，扩为 33 套。

版本号 2.11.197 → 2.11.198，缓存标记 2.11.198-cadf-gated。
