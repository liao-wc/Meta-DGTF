# App V2.11.3（2026-11-11，PATCH · 配置面板分帧加载）

## 改动

- Super Agent 配置面板 20+ 接口改分帧加载，进入面板 2ms 可交互。
- 架构页 DSH 事件请求 limit 200→60。
- 配置、目标、SA EML 立即载入，其余区块渐进载入。

## 验证

- 点击配置按钮耗时：2ms
- 面板立即显示：PASS
- 其余区块渐进加载：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
