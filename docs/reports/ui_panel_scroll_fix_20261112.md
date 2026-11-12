# 面板打开首屏跳动修复

时间：2026-11-12 18:08 CST

## 原因

1. `.sheet` 背景是 85% 半透明，面板打开后首屏输入框/欢迎语从下面透出来；
2. `body.panel-open #runlog` 使用 `display:none`，隐藏对话区时浏览器把 `scrollTop` 重置为 0，看起来首屏跳到顶部。

## 修复

- 面板打开时使用不透明背景（native/暗色 `rgba(11,13,18,.985)`）；
- `#runlog` 改为 `visibility:hidden`，保留滚动位置；
- 面板打开时隐藏 composer / welcome / goal-bar，避免透出；
- 打开/关闭面板时恢复对话滚动位置；
- 移除「面板打开时暂停实时轮询」的限制，对话视图继续实时更新。

## 验证

打开前：

    runlog scrollTop = 14423

打开后：

    runlog scrollTop = 14423（未重置）
    composer visibility = hidden
    sheet background = rgba(11,13,18,0.984)

关闭后：

    runlog scrollTop = 14423

截图：`docs/ui_panel_opaque_20261112.png`