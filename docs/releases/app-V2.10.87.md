# App V2.10.87（2026-11-11，PATCH · 70% 玻璃表面）

## 改动

- 侧边栏、输入框、对话视图改为 70% 透明玻璃。
- 侧边栏按钮同步玻璃背景。
- 原生/亮色/暗色主题分别使用对应玻璃色。

## 验证

- drawer/composer/runlog rgba(...,0.7)：PASS
- 玻璃模糊：PASS
- 侧边栏按钮：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
