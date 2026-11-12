# 首屏 Super Agent 卡片

时间：2026-11-12 18:42 CST

## 新增

- 首屏新增 Super Agent 卡片；
- 显示状态：待命 / 运行中 / 已完成 / 需重试；
- 显示最近统一输出摘要；
- 显示子1/子2/子3 状态；
- 「打开」直接进入 Super Agent 配置面板；
- 仅在空态首屏显示，不干扰会话视图。

## 实机验证

    body = stage-empty
    visible = true
    state = 已完成
    last = Super Agent 统一输出 ...
    children = 子1 · 完成 子2 · 完成 子3 · 完成

截图：docs/ui_home_super_agent_20261112.png

## 同时修复

- 首屏实时镜像有限重试启动；
- DSH 运行中计时器每秒更新；
- 卡片固定 12px 间距；
- 实机验收收尾分步回首屏。