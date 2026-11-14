# App V2.11.190 发布说明

日期：2026-11-14
主题：APP 头部显示外部凭证与经验状态

## 改动

统一 Super Agent 视图头部新增：

#sa-ext-status

显示：

- GitHub 已配置 / 未配置；
- 飞书 已配置 / 未配置；
- 经验记忆条数；
- 平均质量。

数据源：

- /api/super_agent/outbox/credentials
- /api/super_agent/experience?limit=1

不显示任何密钥值。

## 验证

完整两轮 Selenium：

page.loaded / draft.restored / click / turn1.output /
header.visible / ext.status.visible /
content.no_runtime_group / turn2.preserved（2轮2回复）/
turn2.no_waiting / screenshot 全 PASS

状态文本：

GitHub 未配置 · 飞书 未配置 · 经验 103 条 · 质量 0.793

截图：outputs/super_agent_browser_check.png（75477B）

版本号 2.11.189 → 2.11.190，缓存标记 2.11.190-ext-status。
