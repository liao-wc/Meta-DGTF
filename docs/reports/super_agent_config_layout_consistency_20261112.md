# Super Agent 配置卡片布局统一

时间：2026-11-12 18:18 CST

## 改动

- 恢复首屏输入框与对话视图可见；
- 面板打开时保留对话滚动位置；
- 调度台改为标准 `sa-sec` 配置分区；
- 卡片背景使用 App 的 `var(--s1)`，边框 `var(--hair)`，圆角 10px；
- 状态芯片/子会话标签使用 App 的 `--s2`、`--hair` 主题变量；
- 卡内标题移除，统一由配置分区标题 `Super Agent 调度台` 承担。

## 验证

    composer visibility = visible
    runlog visibility = visible
    打开前 scrollTop = 16778.4
    打开后 scrollTop = 16778.4
    调度台卡片高度 = 301
    卡片背景 = var(--s1)

截图：docs/ui_config_consistent_20261112.png

## 说明

面板使用 85% 透明背景；首屏内容在面板后面保持原位置，不再消失或跳顶。