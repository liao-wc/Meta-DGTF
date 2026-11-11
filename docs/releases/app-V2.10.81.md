# App V2.10.81（2026-11-11，PATCH · 视图冲突与主题收口）

## 改动

- 修复 body 同时带 stage-empty/stage-run 导致欢迎页与对话视图重叠。
- 进入 Super Agent/DSH 统一输出时移除 stage-empty。
- 原生主题恢复最初 App：白画布 + 深色输入卡/运行区，并设为默认。
- 亮/暗主题 v2 保留；主题菜单：原生 / 跟随系统 / 亮色 / 暗色。

## 验证

- 对话视图冲突：PASS
- body class=stage-run：PASS
- welcome 隐藏：PASS
- 原生主题：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
