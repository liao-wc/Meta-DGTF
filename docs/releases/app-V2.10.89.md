# App V2.10.89（2026-11-11，PATCH · 半透明无玻璃表面）

## 改动

- 侧边栏、输入框、对话视图恢复 70% 半透明。
- 不使用 backdrop-filter，无玻璃模糊。
- 侧边栏按钮恢复普通样式。
- 原生主题对话视图保持白底深字。

## 验证

- drawer/composer/runlog rgba(...,0.7)：PASS
- backdrop-filter none：PASS
- 文字可读：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
