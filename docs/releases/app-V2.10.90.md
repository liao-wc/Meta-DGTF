# App V2.10.90（2026-11-11，PATCH · 80% 透明表面）

## 改动

- 侧边栏、输入框、对话视图改为 80% 透明。
- 不使用玻璃模糊。
- 原生主题对话视图保持白底深字。

## 验证

- drawer/composer/runlog rgba(...,0.8)：PASS
- backdrop-filter none：PASS
- App 全量验收：PASS
- app_version_check：PASS
- 固定浏览器复用 / 无命令窗口：PASS

## 说明

未 push；私有冻结版本。
