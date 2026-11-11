# App V2.10.88（2026-11-11，PATCH · 取消玻璃效果）

## 改动

- 取消侧边栏、输入框、对话视图的玻璃/透明效果，恢复不透明表面。
- 侧边栏按钮恢复普通透明样式。
- 原生主题对话视图保持白底深字。

## 验证

- drawer rgb(14,17,24)：PASS
- composer rgb(22,23,28)：PASS
- runlog rgb(255,255,255)：PASS
- backdrop-filter none：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
