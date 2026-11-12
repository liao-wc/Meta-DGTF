# Super Agent 调度台移入配置面板

时间：2026-11-12 18:15 CST

## 改动

- Super Agent 调度台从 Agent 面板移入「Super Agent 配置」页顶部；
- 作为独立卡片展示：状态芯片、子会话状态、实时输出、统一输出、元信息；
- 配置页滚动顺序：调度台 → Super Agent 概览 → 会话与健康 → 目标 → 其余配置；
- 全局状态条在首屏/会话视图可见，面板或抽屉打开时隐藏；
- 状态条前缀显示 Super Agent [待命/运行中/已完成/需重试]。

## 验证

    Agent 配置页 active = true
    调度台卡片可见 = true
    卡片高度 = 301
    统一输出 = 子1/子2/子3 汇总

截图：docs/ui_super_agent_config_card_20261112.png

## 版本

App 2.11.31，缓存标签 2.11.31-ui-console16。