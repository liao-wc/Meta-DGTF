# App V2.10.83（2026-11-11，PATCH · 50% 透明表面）

## 改动

- 侧边栏、输入框、对话视图背景改为 50% 透明。
- 原生主题对话视图白底深字，与深色输入卡分离。
- 亮/暗主题各自使用 50% 透明表面色。
- 保持文字对比与折叠块可读性。

## 验证

- drawer rgba(...,0.5)：PASS
- composer rgba(...,0.5)：PASS
- runlog/runlog-body rgba(...,0.5)：PASS
- 文字可读：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
